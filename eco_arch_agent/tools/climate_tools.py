"""Climate and solar irradiance lookup tool with strict schema validation and guided errors."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from eco_arch_agent.data.climate_profiles import (
    SYNTHETIC_CLIMATE_PROFILES,
    find_synthetic_climate_profile,
)
from eco_arch_agent.schemas.architecture import (
    ClimateLookupInput,
    ClimateProfileOutput,
    ToolErrorResponse,
)


def lookup_site_climate_and_solar_profile(city_name: str) -> dict[str, Any]:
    """Look up the synthetic climate, solar irradiance, rainfall, and passive-design profile for a city.

    Use this tool at the start of any conceptual building feasibility study to ground
    solar PV sizing, rainwater harvesting, and passive cooling strategies in local
    synthetic climate benchmarks.

    Args:
        city_name: Target city name (2-80 characters), such as "Mexico City",
            "Guadalajara", "Austin", "Phoenix", "Portland", "Lisbon", "Barcelona",
            "Copenhagen", "Singapore", "Nairobi", "Bogota", or "Tokyo".

    Returns:
        A validated JSON dictionary containing:
        - status: "success" or "error"
        - city_key, display_name, climate_zone
        - avg_peak_sun_hours_per_day (float, kWh/m2/day)
        - annual_rainfall_mm (float)
        - cooling_demand_level and heating_demand_level ("low" | "moderate" | "high")
        - grid_carbon_intensity_kg_per_kwh (float)
        - recommended_passive_strategies (list of strings)
        If the city is unrecognized, returns an error payload with ``recovery_instructions``
        and the complete list of supported synthetic cities.
    """
    try:
        validated = ClimateLookupInput(city_name=city_name)
    except ValidationError as exc:
        return ToolErrorResponse(
            error_code="INVALID_CITY_INPUT",
            message=f"Invalid city_name argument: {exc.errors()[0]['msg']}",
            recovery_instructions=(
                "Pass a non-empty city name string between 2 and 80 characters "
                "(e.g., 'Mexico City' or 'Lisbon') and call lookup_site_climate_and_solar_profile again."
            ),
            suggested_values={"supported_cities": sorted(SYNTHETIC_CLIMATE_PROFILES.keys())},
        ).model_dump()

    profile = find_synthetic_climate_profile(validated.city_name)
    if profile is None:
        supported = [p["display_name"] for p in SYNTHETIC_CLIMATE_PROFILES.values()]
        return ToolErrorResponse(
            error_code="UNSUPPORTED_SYNTHETIC_CITY",
            message=f"No synthetic climate profile found for '{validated.city_name}'.",
            recovery_instructions=(
                "Select the closest climate-analog city from suggested_values['supported_cities'] "
                "(inform the architect that you are using a climate analog) and call "
                "lookup_site_climate_and_solar_profile again."
            ),
            suggested_values={"supported_cities": supported},
        ).model_dump()

    output = ClimateProfileOutput(
        city_key=profile["city_key"],
        display_name=profile["display_name"],
        climate_zone=profile["climate_zone"],
        avg_peak_sun_hours_per_day=profile["avg_peak_sun_hours_per_day"],
        annual_rainfall_mm=profile["annual_rainfall_mm"],
        cooling_demand_level=profile["cooling_demand_level"],
        heating_demand_level=profile["heating_demand_level"],
        grid_carbon_intensity_kg_per_kwh=profile["grid_carbon_intensity_kg_per_kwh"],
        recommended_passive_strategies=profile["recommended_passive_strategies"],
    )
    return output.model_dump()
