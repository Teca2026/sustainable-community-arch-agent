"""Strict Pydantic v2 input and output JSON schemas for sustainable architecture tools.

Every tool validates inputs against a strict schema (`extra="forbid"`) and serializes
outputs through a corresponding response model, guaranteeing predictable JSON contracts
for LLM tool-calling and automated regression tests.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictSchema(BaseModel):
    """Base schema rejecting unknown fields to prevent hallucinated tool arguments."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ToolErrorResponse(StrictSchema):
    """Guided error response returned to the LLM with actionable recovery instructions."""

    status: Literal["error"] = "error"
    error_code: str = Field(..., description="Machine-readable error category.")
    message: str = Field(..., description="Human-readable explanation of what failed.")
    recovery_instructions: str = Field(
        ...,
        description="Concrete step-by-step guidance telling the LLM how to fix inputs and retry.",
    )
    suggested_values: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional valid parameter options or computed minimum thresholds.",
    )


class ClimateLookupInput(StrictSchema):
    """Input schema for looking up a synthetic site climate and solar profile."""

    city_name: str = Field(
        ...,
        min_length=2,
        max_length=80,
        description="Target city name (e.g., 'Mexico City', 'Lisbon', 'Austin', 'Portland').",
    )


class ClimateProfileOutput(StrictSchema):
    """Structured synthetic climate, solar irradiance, rainfall, and passive-design profile."""

    status: Literal["success"] = "success"
    city_key: str = Field(..., description="Normalized canonical synthetic city key.")
    display_name: str = Field(..., description="Human-readable city and country name.")
    climate_zone: str = Field(..., description="Koppen-inspired synthetic climate classification.")
    avg_peak_sun_hours_per_day: float = Field(
        ..., gt=0, description="Average daily peak solar irradiance hours (kWh/m2/day)."
    )
    annual_rainfall_mm: float = Field(
        ..., ge=0, description="Synthetic mean annual rainfall in millimeters."
    )
    cooling_demand_level: Literal["low", "moderate", "high"]
    heating_demand_level: Literal["low", "moderate", "high"]
    grid_carbon_intensity_kg_per_kwh: float = Field(
        ..., gt=0, description="Synthetic regional grid emission factor in kg CO2e per kWh."
    )
    recommended_passive_strategies: list[str] = Field(
        ..., description="Climate-matched passive architecture recommendations."
    )
    synthetic_data_notice: str = Field(
        default="Synthetic early-stage climate benchmark for educational modeling only."
    )


class SpaceAllocationInput(StrictSchema):
    """Input schema for calculating community building floor area and green-space ratios."""

    lot_area_sqm: float = Field(
        ...,
        gt=100,
        le=500_000,
        description="Total site parcel area in square meters (100 to 500,000 sqm).",
    )
    floors: int = Field(
        ...,
        ge=1,
        le=15,
        description="Number of above-ground building stories (1 to 15).",
    )
    target_residents: int = Field(
        ...,
        ge=4,
        le=2000,
        description="Target resident population housed in the community building.",
    )
    lot_coverage_ratio: float = Field(
        default=0.60,
        ge=0.25,
        le=0.80,
        description="Fraction of lot covered by the building footprint (0.25 to 0.80).",
    )
    green_space_target_pct: float = Field(
        default=0.35,
        ge=0.15,
        le=0.85,
        description="Target total green space (ground courtyard + green roof) as fraction of lot area.",
    )
    include_coworking: bool = Field(
        default=True,
        description="Whether to allocate a shared community coworking hub.",
    )
    include_shared_laundry: bool = Field(
        default=True,
        description="Whether to allocate a shared heat-pump laundry facility with greywater capture.",
    )
    rooftop_garden_share: float = Field(
        default=0.40,
        ge=0.0,
        le=0.85,
        description="Fraction of usable rooftop reserved for communal garden vs. solar PV.",
    )


class SpaceAllocationOutput(StrictSchema):
    """Validated space program breakdown including social spaces, green areas, and roof splits."""

    status: Literal["success"] = "success"
    lot_area_sqm: float
    floors: int
    target_residents: int
    building_footprint_sqm: float
    gross_floor_area_sqm: float
    residential_area_sqm: float
    sqm_per_resident: float
    circulation_and_core_sqm: float
    coworking_area_sqm: float
    coworking_seats: int
    shared_laundry_area_sqm: float
    shared_laundry_machine_pairs: int
    ground_courtyard_green_sqm: float
    rooftop_usable_sqm: float
    rooftop_garden_sqm: float
    rooftop_solar_available_sqm: float
    total_green_space_sqm: float
    achieved_green_space_ratio: float
    green_target_met: bool
    rooftop_conflict_warning: str | None = None
    social_interaction_score_100: int = Field(..., ge=0, le=100)


class EnergyGreywaterInput(StrictSchema):
    """Input schema for modeling rooftop solar PV, passive cooling, and laundry-to-garden greywater."""

    city_name: str = Field(
        ...,
        min_length=2,
        max_length=80,
        description="Target city name matching a synthetic climate profile.",
    )
    target_residents: int = Field(..., ge=4, le=2000, description="Total residents served.")
    gross_floor_area_sqm: float = Field(..., gt=100, description="Total building GFA in sqm.")
    rooftop_solar_available_sqm: float = Field(
        ..., ge=0, description="Unshaded rooftop area allocated to solar PV panels in sqm."
    )
    total_green_space_sqm: float = Field(
        ..., ge=0, description="Total landscaped courtyard + green roof area requiring irrigation."
    )
    shared_laundry_machine_pairs: int = Field(
        ..., ge=0, description="Number of shared high-efficiency heat-pump washer/dryer pairs."
    )
    sustainability_budget_usd: float = Field(
        ...,
        gt=1000,
        le=50_000_000,
        description="Dedicated budget in USD for renewable energy, greywater, rainwater, and passive upgrades.",
    )
    enable_passive_cooling: bool = Field(
        default=True,
        description="Include cross-ventilation, solar shading, and courtyard cooling measures.",
    )
    enable_biosolar_roof: bool = Field(
        default=False,
        description="Elevate PV panels above native sedum green roof to recover shared roof area (+12% PV cost).",
    )


class EnergyGreywaterOutput(StrictSchema):
    """Closed-loop renewable energy, water recycling, carbon, and budget feasibility output."""

    status: Literal["success"] = "success"
    city_key: str
    solar_capacity_kwp: float
    annual_solar_generation_kwh: float
    annual_building_electricity_demand_kwh: float
    renewable_energy_offset_pct: float
    annual_laundry_greywater_recovered_liters: float
    annual_rainwater_harvested_liters: float
    annual_green_space_irrigation_demand_liters: float
    irrigation_demand_met_by_closed_loop_pct: float
    annual_co2_avoided_kg: float
    estimated_sustainability_capex_usd: float
    sustainability_budget_usd: float
    budget_variance_usd: float = Field(
        ..., description="Positive means under budget; negative means over budget."
    )
    within_budget: bool
    estimated_simple_payback_years: float
    closed_loop_highlights: list[str]
    optimization_hints: list[str]


class StandardsSearchInput(StrictSchema):
    """Input schema for semantic retrieval from the persistent green-building standards store."""

    query: str = Field(
        ...,
        min_length=3,
        max_length=200,
        description="Natural-language search query (e.g., 'biosolar roof greywater laundry irrigation').",
    )
    top_k: int = Field(default=3, ge=1, le=8, description="Maximum guidelines to return.")
    min_relevance_score: float = Field(
        default=0.12,
        ge=0.0,
        le=1.0,
        description="Minimum cosine relevance floor required to return a match.",
    )


class StandardGuidelineHit(StrictSchema):
    """Single retrieved synthetic green-building guideline with provenance and score."""

    guideline_id: str
    framework: str
    category: str
    title: str
    requirement: str
    target_metric: str
    relevance_score: float


class StandardsSearchOutput(StrictSchema):
    """Structured result from the persistent vector store / Vertex AI Search adapter."""

    status: Literal["success"] = "success"
    query: str
    backend: Literal["sqlite_vector_store", "vertex_ai_search"]
    results: list[StandardGuidelineHit]


class FeasibilityBriefExportInput(StrictSchema):
    """Input schema for the Human-in-the-Loop gated concept brief export tool."""

    project_title: str = Field(
        ..., min_length=3, max_length=120, description="Short title for the concept brief."
    )
    city_name: str = Field(..., min_length=2, max_length=80)
    executive_summary: str = Field(..., min_length=20, max_length=2500)
    space_program_summary: str = Field(..., min_length=10, max_length=2000)
    closed_loop_systems_summary: str = Field(..., min_length=10, max_length=2000)
    tradeoff_notes: str = Field(..., min_length=10, max_length=2000)
    estimated_sustainability_capex_usd: float = Field(..., ge=0)
    renewable_offset_pct: float = Field(..., ge=0, le=200)
    closed_loop_irrigation_pct: float = Field(..., ge=0, le=200)
    architect_approval_notes: str = Field(
        default="Approved by reviewing architect via HITL confirmation.",
        max_length=500,
    )


class FeasibilityBriefExportOutput(StrictSchema):
    """Confirmation payload returned after human approval and export of the brief."""

    status: Literal["success"] = "success"
    export_id: str
    markdown_path: str
    json_path: str
    human_confirmed: bool
    pii_scrubbed: bool
    message: str


class FeasibilityExecutiveSummary(StrictSchema):
    """Structured output schema used to constrain the final brief formatting sub-agent."""

    project_title: str
    city: str
    climate_zone: str
    gross_floor_area_sqm: float
    total_green_space_sqm: float
    coworking_seats: int
    shared_laundry_pairs: int
    solar_capacity_kwp: float
    renewable_offset_pct: float
    closed_loop_irrigation_pct: float
    estimated_sustainability_capex_usd: float
    within_budget: bool
    key_tradeoffs_resolved: list[str]
    applicable_green_standards: list[str]
    conceptual_disclaimer: str


def export_all_json_schemas() -> dict[str, dict[str, Any]]:
    """Return formal JSON Schema definitions for all tool input and output contracts."""
    models: list[type[BaseModel]] = [
        ClimateLookupInput,
        ClimateProfileOutput,
        SpaceAllocationInput,
        SpaceAllocationOutput,
        EnergyGreywaterInput,
        EnergyGreywaterOutput,
        StandardsSearchInput,
        StandardsSearchOutput,
        FeasibilityBriefExportInput,
        FeasibilityBriefExportOutput,
        FeasibilityExecutiveSummary,
        ToolErrorResponse,
    ]
    return {model.__name__: model.model_json_schema() for model in models}
