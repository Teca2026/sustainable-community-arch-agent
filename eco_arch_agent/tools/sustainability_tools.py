"""Closed-loop renewable energy, greywater recycling, carbon, and CapEx estimator."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from eco_arch_agent.data.climate_profiles import (
    SYNTHETIC_CLIMATE_PROFILES,
    find_synthetic_climate_profile,
)
from eco_arch_agent.schemas.architecture import (
    EnergyGreywaterInput,
    EnergyGreywaterOutput,
    ToolErrorResponse,
)

# Synthetic early-stage engineering factors
PV_KWP_PER_SQM = 0.195  # ~195 Wp/sqm modern bifacial/monocrystalline module density
PV_PERFORMANCE_RATIO = 0.80
BIOSOLAR_EFFICIENCY_BONUS = 1.05  # Evaporative green-roof cooling improves PV yield
BIOSOLAR_AREA_RECOVERY_FACTOR = 1.35  # Elevated racking recovers dual-use roof area

BASE_KWH_PER_SQM_YEAR = 48.0
BASE_KWH_PER_RESIDENT_YEAR = 1150.0
PASSIVE_COOLING_SAVINGS_PCT = {"low": 0.08, "moderate": 0.16, "high": 0.24}
SHARED_LAUNDRY_ENERGY_SAVINGS_KWH_PER_RESIDENT = 210.0

# Closed-loop water factors
LAUNDRY_WASH_LITERS_PER_RESIDENT_DAY = 18.0
GREYWATER_RECOVERY_EFFICIENCY = 0.72
IRRIGATION_LITERS_PER_SQM_YEAR = {"low": 420.0, "moderate": 680.0, "high": 950.0}
RAINWATER_RUNOFF_COEFFICIENT = 0.75

# Synthetic CapEx cost factors (USD)
PV_COST_PER_KWP_USD = 1450.0
BIOSOLAR_RACKING_PREMIUM_MULTIPLIER = 1.12
GREYWATER_SYSTEM_BASE_USD = 14_000.0
GREYWATER_COST_PER_LAUNDRY_PAIR_USD = 2400.0
RAINWATER_CISTERN_COST_PER_SQM_GREEN_USD = 32.0
PASSIVE_COOLING_ENVELOPE_COST_PER_SQM_GFA_USD = 18.0
ELECTRICITY_TARIFF_USD_PER_KWH = 0.18
WATER_TARIFF_USD_PER_1000L = 3.20


def estimate_closed_loop_energy_and_greywater(
    city_name: str,
    target_residents: int,
    gross_floor_area_sqm: float,
    rooftop_solar_available_sqm: float,
    total_green_space_sqm: float,
    shared_laundry_machine_pairs: int,
    sustainability_budget_usd: float,
    enable_passive_cooling: bool = True,
    enable_biosolar_roof: bool = False,
) -> dict[str, Any]:
    """Model rooftop solar PV, passive cooling, closed-loop laundry greywater irrigation, and CapEx.

    Quantifies the closed-loop synergy linking shared heat-pump laundry facilities
    (wastewater recycled into drip irrigation for communal green spaces), rooftop solar PV
    (optionally elevated as a biosolar roof over green roofs), rainwater harvesting, CO2
    avoided, and CapEx variance against the project's sustainability budget.

    Args:
        city_name: Target city matching a synthetic climate profile (e.g., "Mexico City").
        target_residents: Number of building residents (4 to 2000).
        gross_floor_area_sqm: Total building gross floor area in square meters (> 100).
        rooftop_solar_available_sqm: Rooftop area available for PV panels in square meters (>= 0).
        total_green_space_sqm: Total landscaped green area (courtyard + roof) in square meters (>= 0).
        shared_laundry_machine_pairs: Number of shared heat-pump washer/dryer pairs (>= 0).
        sustainability_budget_usd: Budget dedicated to sustainability systems in USD (> 1000).
        enable_passive_cooling: Include passive shading, cross-ventilation, and courtyard cooling.
        enable_biosolar_roof: Elevate PV panels over native sedum green roofs to increase effective
            PV area and cooling yield at a 12% racking premium.

    Returns:
        A validated JSON dictionary containing solar capacity (kWp), annual generation (kWh),
        renewable energy offset (%), closed-loop greywater + rainwater irrigation coverage (%),
        annual CO2 avoided (kg), sustainability CapEx (USD), budget compliance flag, and
        concrete optimization hints when over budget or under target.
    """
    try:
        params = EnergyGreywaterInput(
            city_name=city_name,
            target_residents=target_residents,
            gross_floor_area_sqm=gross_floor_area_sqm,
            rooftop_solar_available_sqm=rooftop_solar_available_sqm,
            total_green_space_sqm=total_green_space_sqm,
            shared_laundry_machine_pairs=shared_laundry_machine_pairs,
            sustainability_budget_usd=sustainability_budget_usd,
            enable_passive_cooling=enable_passive_cooling,
            enable_biosolar_roof=enable_biosolar_roof,
        )
    except ValidationError as exc:
        err = exc.errors()[0]
        field_name = ".".join(str(p) for p in err.get("loc", []))
        return ToolErrorResponse(
            error_code="INVALID_SUSTAINABILITY_INPUT",
            message=f"Parameter '{field_name}' failed validation: {err['msg']}",
            recovery_instructions=(
                "Ensure numeric parameters are positive and within valid bounds "
                "(sustainability_budget_usd > 1000, gross_floor_area_sqm > 100, target_residents >= 4), "
                "then call estimate_closed_loop_energy_and_greywater again."
            ),
        ).model_dump()

    climate = find_synthetic_climate_profile(params.city_name)
    if climate is None:
        return ToolErrorResponse(
            error_code="UNKNOWN_CITY_FOR_ENERGY_MODEL",
            message=f"Cannot model solar/rainfall for unknown synthetic city '{params.city_name}'.",
            recovery_instructions=(
                "Call lookup_site_climate_and_solar_profile first to select a supported city "
                "or climate analog, then pass its canonical city_key here."
            ),
            suggested_values={"supported_city_keys": sorted(SYNTHETIC_CLIMATE_PROFILES.keys())},
        ).model_dump()

    # 1. Solar PV sizing & annual generation
    effective_pv_area = params.rooftop_solar_available_sqm
    if params.enable_biosolar_roof and params.total_green_space_sqm > 0:
        effective_pv_area = round(
            params.rooftop_solar_available_sqm * BIOSOLAR_AREA_RECOVERY_FACTOR, 2
        )

    solar_capacity_kwp = round(effective_pv_area * PV_KWP_PER_SQM, 2)
    pv_yield_factor = PV_PERFORMANCE_RATIO * (
        BIOSOLAR_EFFICIENCY_BONUS if params.enable_biosolar_roof else 1.0
    )
    annual_solar_kwh = round(
        solar_capacity_kwp * climate["avg_peak_sun_hours_per_day"] * 365.0 * pv_yield_factor, 1
    )

    # 2. Annual building electricity demand with passive cooling & shared heat-pump laundry
    cooling_level = climate["cooling_demand_level"]
    baseline_demand_kwh = (
        params.gross_floor_area_sqm * BASE_KWH_PER_SQM_YEAR
        + params.target_residents * BASE_KWH_PER_RESIDENT_YEAR
    )
    passive_discount = PASSIVE_COOLING_SAVINGS_PCT[cooling_level] if params.enable_passive_cooling else 0.0
    laundry_savings_kwh = (
        params.target_residents * SHARED_LAUNDRY_ENERGY_SAVINGS_KWH_PER_RESIDENT
        if params.shared_laundry_machine_pairs > 0
        else 0.0
    )
    annual_demand_kwh = round(
        max(1000.0, baseline_demand_kwh * (1.0 - passive_discount) - laundry_savings_kwh), 1
    )
    renewable_offset_pct = round(min(150.0, (annual_solar_kwh / annual_demand_kwh) * 100.0), 1)

    # 3. Closed-loop water: shared laundry greywater + rainwater -> communal green spaces
    if params.shared_laundry_machine_pairs > 0:
        annual_greywater_liters = round(
            params.target_residents
            * LAUNDRY_WASH_LITERS_PER_RESIDENT_DAY
            * 365.0
            * GREYWATER_RECOVERY_EFFICIENCY,
            1,
        )
    else:
        annual_greywater_liters = 0.0

    # Assume effective roof catchment ~ rooftop solar + 40% of total green space (rough roof proxy)
    catchment_area_sqm = max(params.rooftop_solar_available_sqm, params.gross_floor_area_sqm * 0.22)
    annual_rainwater_liters = round(
        catchment_area_sqm * climate["annual_rainfall_mm"] * RAINWATER_RUNOFF_COEFFICIENT, 1
    )
    irrigation_demand_liters = round(
        params.total_green_space_sqm * IRRIGATION_LITERS_PER_SQM_YEAR[cooling_level], 1
    )
    if irrigation_demand_liters > 0:
        closed_loop_irrigation_pct = round(
            min(
                100.0,
                ((annual_greywater_liters + annual_rainwater_liters) / irrigation_demand_liters)
                * 100.0,
            ),
            1,
        )
    else:
        closed_loop_irrigation_pct = 0.0

    # 4. Carbon savings & CapEx
    total_kwh_avoided = annual_solar_kwh + (baseline_demand_kwh - annual_demand_kwh)
    annual_co2_avoided_kg = round(
        total_kwh_avoided * climate["grid_carbon_intensity_kg_per_kwh"], 1
    )

    pv_capex = solar_capacity_kwp * PV_COST_PER_KWP_USD * (
        BIOSOLAR_RACKING_PREMIUM_MULTIPLIER if params.enable_biosolar_roof else 1.0
    )
    greywater_capex = (
        GREYWATER_SYSTEM_BASE_USD
        + params.shared_laundry_machine_pairs * GREYWATER_COST_PER_LAUNDRY_PAIR_USD
        if params.shared_laundry_machine_pairs > 0
        else 0.0
    )
    rainwater_capex = params.total_green_space_sqm * RAINWATER_CISTERN_COST_PER_SQM_GREEN_USD
    passive_capex = (
        params.gross_floor_area_sqm * PASSIVE_COOLING_ENVELOPE_COST_PER_SQM_GFA_USD
        if params.enable_passive_cooling
        else 0.0
    )
    total_capex_usd = round(pv_capex + greywater_capex + rainwater_capex + passive_capex, 2)
    budget_variance_usd = round(params.sustainability_budget_usd - total_capex_usd, 2)
    within_budget = budget_variance_usd >= 0

    annual_utility_savings_usd = (
        total_kwh_avoided * ELECTRICITY_TARIFF_USD_PER_KWH
        + (min(annual_greywater_liters + annual_rainwater_liters, irrigation_demand_liters) / 1000.0)
        * WATER_TARIFF_USD_PER_1000L
    )
    payback_years = round(
        total_capex_usd / max(annual_utility_savings_usd, 1.0), 1
    )

    highlights = [
        (
            f"Shared heat-pump laundry recovers {annual_greywater_liters:,.0f} L/yr of filtered "
            "greywater routed directly to communal green-space drip irrigation."
        ),
        (
            f"Rooftop PV ({solar_capacity_kwp} kWp) generates {annual_solar_kwh:,.0f} kWh/yr, "
            f"offsetting {renewable_offset_pct}% of modeled building electricity demand."
        ),
        (
            f"Combined greywater + rainwater covers {closed_loop_irrigation_pct}% of annual "
            "green-space irrigation demand and avoids "
            f"{annual_co2_avoided_kg:,.0f} kg CO2e/yr."
        ),
    ]

    optimization_hints: list[str] = []
    if not within_budget:
        optimization_hints.append(
            f"Over sustainability budget by ${abs(budget_variance_usd):,.2f}. Consider phasing "
            "PV capacity, simplifying passive envelope scope, or lowering rooftop_garden_share "
            "to avoid biosolar racking premiums."
        )
    if renewable_offset_pct < 35.0 and not params.enable_biosolar_roof:
        optimization_hints.append(
            "Renewable offset is below 35%. Consider enabling enable_biosolar_roof=True or "
            "re-running calculate_community_space_allocation with a lower rooftop_garden_share."
        )
    if closed_loop_irrigation_pct < 65.0 and params.shared_laundry_machine_pairs == 0:
        optimization_hints.append(
            "Enable shared laundry facilities to unlock closed-loop greywater irrigation."
        )

    output = EnergyGreywaterOutput(
        city_key=climate["city_key"],
        solar_capacity_kwp=solar_capacity_kwp,
        annual_solar_generation_kwh=annual_solar_kwh,
        annual_building_electricity_demand_kwh=annual_demand_kwh,
        renewable_energy_offset_pct=renewable_offset_pct,
        annual_laundry_greywater_recovered_liters=annual_greywater_liters,
        annual_rainwater_harvested_liters=annual_rainwater_liters,
        annual_green_space_irrigation_demand_liters=irrigation_demand_liters,
        irrigation_demand_met_by_closed_loop_pct=closed_loop_irrigation_pct,
        annual_co2_avoided_kg=annual_co2_avoided_kg,
        estimated_sustainability_capex_usd=total_capex_usd,
        sustainability_budget_usd=params.sustainability_budget_usd,
        budget_variance_usd=budget_variance_usd,
        within_budget=within_budget,
        estimated_simple_payback_years=payback_years,
        closed_loop_highlights=highlights,
        optimization_hints=optimization_hints,
    )
    return output.model_dump()
