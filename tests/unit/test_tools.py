"""Unit tests for all domain tools, closed-loop math, HITL exports, and guided error handling."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from eco_arch_agent.tools import (
    approve_and_export_feasibility_brief,
    calculate_community_space_allocation,
    estimate_closed_loop_energy_and_greywater,
    finalize_design_refinement,
    lookup_site_climate_and_solar_profile,
    search_green_building_standards,
)


def test_climate_lookup_supports_city_and_alias() -> None:
    res = lookup_site_climate_and_solar_profile("CDMX")
    assert res["status"] == "success"
    assert res["city_key"] == "mexico_city"
    assert res["avg_peak_sun_hours_per_day"] > 4.0


def test_climate_lookup_returns_guided_error_for_unknown_city() -> None:
    res = lookup_site_climate_and_solar_profile("Atlantis")
    assert res["status"] == "error"
    assert res["error_code"] == "UNSUPPORTED_SYNTHETIC_CITY"
    assert "recovery_instructions" in res
    assert len(res["suggested_values"]["supported_cities"]) >= 10


def test_space_allocation_computes_social_amenities_and_rooftop_warning() -> None:
    res = calculate_community_space_allocation(
        lot_area_sqm=1200,
        floors=4,
        target_residents=80,
        lot_coverage_ratio=0.55,
        green_space_target_pct=0.35,
        include_coworking=True,
        include_shared_laundry=True,
        rooftop_garden_share=0.60,
    )
    assert res["status"] == "success"
    assert res["coworking_seats"] >= 10
    assert res["shared_laundry_machine_pairs"] >= 5
    assert res["green_target_met"] is True
    assert res["rooftop_conflict_warning"] is not None


def test_space_allocation_guided_recovery_on_overcrowding() -> None:
    res = calculate_community_space_allocation(
        lot_area_sqm=500,
        floors=1,
        target_residents=60,
    )
    assert res["status"] == "error"
    assert res["error_code"] == "INSUFFICIENT_LIVABLE_FLOOR_AREA"
    assert res["suggested_values"]["recommended_min_floors"] >= 4
    assert "Increase floors" in res["recovery_instructions"]


def test_closed_loop_energy_and_greywater_models_biosolar_and_budget() -> None:
    base = estimate_closed_loop_energy_and_greywater(
        city_name="Lisbon",
        target_residents=60,
        gross_floor_area_sqm=2400,
        rooftop_solar_available_sqm=260,
        total_green_space_sqm=520,
        shared_laundry_machine_pairs=5,
        sustainability_budget_usd=220_000,
        enable_passive_cooling=True,
        enable_biosolar_roof=False,
    )
    assert base["status"] == "success"
    assert base["annual_laundry_greywater_recovered_liters"] > 200_000
    assert base["irrigation_demand_met_by_closed_loop_pct"] > 50.0
    assert base["within_budget"] is True

    biosolar = estimate_closed_loop_energy_and_greywater(
        city_name="Lisbon",
        target_residents=60,
        gross_floor_area_sqm=2400,
        rooftop_solar_available_sqm=260,
        total_green_space_sqm=520,
        shared_laundry_machine_pairs=5,
        sustainability_budget_usd=80_000,
        enable_passive_cooling=True,
        enable_biosolar_roof=True,
    )
    assert biosolar["annual_solar_generation_kwh"] > base["annual_solar_generation_kwh"]
    assert biosolar["within_budget"] is False
    assert any("Over sustainability budget" in hint for hint in biosolar["optimization_hints"])


def test_standards_search_retrieves_relevant_guidelines_and_enforces_floor() -> None:
    res = search_green_building_standards("shared laundry greywater irrigation garden", top_k=3)
    assert res["status"] == "success"
    ids = [hit["guideline_id"] for hit in res["results"]]
    assert "ECO-WTR-01" in ids

    no_hit = search_green_building_standards("quantum spaceship warp propulsion", min_relevance_score=0.25)
    assert no_hit["status"] == "error"
    assert no_hit["error_code"] == "NO_RELEVANT_STANDARDS_FOUND"
    assert "recovery_instructions" in no_hit


def test_finalize_design_refinement_escalates_loop_context() -> None:
    actions = SimpleNamespace(escalate=False, skip_summarization=False)
    ctx = SimpleNamespace(actions=actions, state={})
    res = finalize_design_refinement(
        review_verdict="All four feasibility gates passed.",
        resolved_tradeoffs=["Enabled elevated biosolar PV over sedum roof"],
        tool_context=ctx,
    )
    assert res["status"] == "approved_to_exit_loop"
    assert actions.escalate is True
    assert actions.skip_summarization is True
    assert ctx.state["critic_verdict"] == "All four feasibility gates passed."


def test_hitl_export_writes_pii_scrubbed_markdown_and_json() -> None:
    ctx = SimpleNamespace(tool_confirmation=SimpleNamespace(confirmed=True))
    res = approve_and_export_feasibility_brief(
        project_title="SolVerde Co-Living Hub",
        city_name="Mexico City",
        executive_summary="Client contact maria.demo@example.com requested a 60-resident eco hub.",
        space_program_summary="40% green space, 18 coworking seats, 5 shared laundry pairs.",
        closed_loop_systems_summary="52 kWp rooftop PV + laundry greywater irrigating courtyard.",
        tradeoff_notes="Elevated biosolar roof resolved solar vs rooftop garden contention.",
        estimated_sustainability_capex_usd=165_000,
        renewable_offset_pct=48.5,
        closed_loop_irrigation_pct=92.0,
        tool_context=ctx,
    )
    assert res["status"] == "success"
    assert res["human_confirmed"] is True
    assert res["pii_scrubbed"] is True

    md_text = Path(res["markdown_path"]).read_text(encoding="utf-8")
    json_payload = json.loads(Path(res["json_path"]).read_text(encoding="utf-8"))
    assert "maria.demo@example.com" not in md_text
    assert "[REDACTED_EMAIL]" in md_text
    assert json_payload["brief"]["city_name"] == "Mexico City"
