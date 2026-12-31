"""Strictly synthetic climate and solar irradiance benchmarks for conceptual modeling.

All figures are synthetic educational approximations designed for reproducible
early-stage feasibility calculations without external API dependencies.
"""

from __future__ import annotations

from typing import Any

SYNTHETIC_CLIMATE_PROFILES: dict[str, dict[str, Any]] = {
    "mexico_city": {
        "city_key": "mexico_city",
        "display_name": "Mexico City, Mexico (Synthetic Profile)",
        "aliases": ["cdmx", "ciudad de mexico", "mexico city"],
        "climate_zone": "Subtropical Highland (Cwb)",
        "avg_peak_sun_hours_per_day": 5.4,
        "annual_rainfall_mm": 820.0,
        "cooling_demand_level": "low",
        "heating_demand_level": "moderate",
        "grid_carbon_intensity_kg_per_kwh": 0.43,
        "recommended_passive_strategies": [
            "High thermal mass walls to dampen diurnal temperature swings",
            "Central planted courtyard for natural daylighting and cross-ventilation",
            "Rainwater cistern sizing tuned for June-September wet season",
            "South-facing clerestory glazing for coworking daylight autonomy",
        ],
    },
    "guadalajara": {
        "city_key": "guadalajara",
        "display_name": "Guadalajara, Mexico (Synthetic Profile)",
        "aliases": ["gdl", "guadalajara"],
        "climate_zone": "Humid Subtropical Highland (Cwa)",
        "avg_peak_sun_hours_per_day": 5.8,
        "annual_rainfall_mm": 940.0,
        "cooling_demand_level": "moderate",
        "heating_demand_level": "low",
        "grid_carbon_intensity_kg_per_kwh": 0.43,
        "recommended_passive_strategies": [
            "Deep shaded verandas and vegetated pergolas protecting coworking facades",
            "Night-flush cross-ventilation through shared breezeways",
            "Biosolar roof combining high-yield PV with evaporative green-roof cooling",
        ],
    },
    "austin": {
        "city_key": "austin",
        "display_name": "Austin, USA (Synthetic Profile)",
        "aliases": ["austin", "austin tx"],
        "climate_zone": "Humid Subtropical (Cfa)",
        "avg_peak_sun_hours_per_day": 5.3,
        "annual_rainfall_mm": 870.0,
        "cooling_demand_level": "high",
        "heating_demand_level": "low",
        "grid_carbon_intensity_kg_per_kwh": 0.39,
        "recommended_passive_strategies": [
            "Exterior west-facade shading louvers and native shade trees in courtyards",
            "High-albedo cool roof or elevated biosolar PV canopy",
            "Drought-tolerant native xeriscaping irrigated with recycled laundry greywater",
        ],
    },
    "phoenix": {
        "city_key": "phoenix",
        "display_name": "Phoenix, USA (Synthetic Profile)",
        "aliases": ["phoenix", "phoenix az"],
        "climate_zone": "Hot Desert (BWh)",
        "avg_peak_sun_hours_per_day": 6.5,
        "annual_rainfall_mm": 205.0,
        "cooling_demand_level": "high",
        "heating_demand_level": "low",
        "grid_carbon_intensity_kg_per_kwh": 0.41,
        "recommended_passive_strategies": [
            "Compact self-shading massing with deeply recessed courtyards",
            "Evaporative microclimate planting fed exclusively by recycled laundry greywater",
            "Maximum solar PV canopy shading over rooftop gardens and communal terraces",
        ],
    },
    "portland": {
        "city_key": "portland",
        "display_name": "Portland, USA (Synthetic Profile)",
        "aliases": ["portland", "portland or"],
        "climate_zone": "Warm-Summer Mediterranean Marine (Csb)",
        "avg_peak_sun_hours_per_day": 3.8,
        "annual_rainfall_mm": 1090.0,
        "cooling_demand_level": "low",
        "heating_demand_level": "high",
        "grid_carbon_intensity_kg_per_kwh": 0.24,
        "recommended_passive_strategies": [
            "Triple-glazed high-insulation envelope with heat-recovery ventilation (HRV)",
            "Large rainwater harvesting storage to capture winter precipitation",
            "South-facing sunspaces adjacent to shared coworking rooms",
        ],
    },
    "lisbon": {
        "city_key": "lisbon",
        "display_name": "Lisbon, Portugal (Synthetic Profile)",
        "aliases": ["lisbon", "lisboa"],
        "climate_zone": "Hot-Summer Mediterranean (Csa)",
        "avg_peak_sun_hours_per_day": 5.5,
        "annual_rainfall_mm": 725.0,
        "cooling_demand_level": "moderate",
        "heating_demand_level": "moderate",
        "grid_carbon_intensity_kg_per_kwh": 0.21,
        "recommended_passive_strategies": [
            "Operable external shutters and Atlantic breeze cross-ventilation corridors",
            "Terraced communal courtyards with drought-adapted Mediterranean flora",
            "Heat-pump shared laundry paired with south-pitched rooftop PV arrays",
        ],
    },
    "barcelona": {
        "city_key": "barcelona",
        "display_name": "Barcelona, Spain (Synthetic Profile)",
        "aliases": ["barcelona", "bcn"],
        "climate_zone": "Hot-Summer Mediterranean (Csa)",
        "avg_peak_sun_hours_per_day": 5.1,
        "annual_rainfall_mm": 640.0,
        "cooling_demand_level": "moderate",
        "heating_demand_level": "moderate",
        "grid_carbon_intensity_kg_per_kwh": 0.20,
        "recommended_passive_strategies": [
            "Interior block patio (Eixample-inspired) creating shaded social microclimate",
            "Solar chimneys and night-purge ventilation for shared workspaces",
            "Greywater reuse from shared laundry prioritized due to summer drought cycles",
        ],
    },
    "copenhagen": {
        "city_key": "copenhagen",
        "display_name": "Copenhagen, Denmark (Synthetic Profile)",
        "aliases": ["copenhagen", "kobenhavn"],
        "climate_zone": "Oceanic Temperate (Cfb)",
        "avg_peak_sun_hours_per_day": 3.1,
        "annual_rainfall_mm": 650.0,
        "cooling_demand_level": "low",
        "heating_demand_level": "high",
        "grid_carbon_intensity_kg_per_kwh": 0.14,
        "recommended_passive_strategies": [
            "Passivhaus-grade airtight timber envelope minimizing thermal bridges",
            "Wind-sheltered winter gardens extending year-round social interaction",
            "Waste-heat recovery from shared laundry drying exhaust into domestic hot water",
        ],
    },
    "singapore": {
        "city_key": "singapore",
        "display_name": "Singapore (Synthetic Profile)",
        "aliases": ["singapore", "sg"],
        "climate_zone": "Tropical Rainforest (Af)",
        "avg_peak_sun_hours_per_day": 4.6,
        "annual_rainfall_mm": 2340.0,
        "cooling_demand_level": "high",
        "heating_demand_level": "low",
        "grid_carbon_intensity_kg_per_kwh": 0.40,
        "recommended_passive_strategies": [
            "Sky-terraces and porous breezy void decks for natural tropical ventilation",
            "Vertical biophilic facade shading reducing solar heat gain on coworking hubs",
            "High-capacity rainwater detention and greywater polishing for lush sky gardens",
        ],
    },
    "nairobi": {
        "city_key": "nairobi",
        "display_name": "Nairobi, Kenya (Synthetic Profile)",
        "aliases": ["nairobi"],
        "climate_zone": "Subtropical Highland (Cwb)",
        "avg_peak_sun_hours_per_day": 5.6,
        "annual_rainfall_mm": 900.0,
        "cooling_demand_level": "low",
        "heating_demand_level": "low",
        "grid_carbon_intensity_kg_per_kwh": 0.12,
        "recommended_passive_strategies": [
            "Naturally ventilated open-air communal galleries with zero mechanical HVAC",
            "High solar yield PV microgrid with battery buffer for shared workspace resilience",
            "Constructed wetland greywater polishing bed feeding edible community gardens",
        ],
    },
    "bogota": {
        "city_key": "bogota",
        "display_name": "Bogota, Colombia (Synthetic Profile)",
        "aliases": ["bogota", "bogotá"],
        "climate_zone": "Subtropical Highland (Cfb)",
        "avg_peak_sun_hours_per_day": 4.4,
        "annual_rainfall_mm": 840.0,
        "cooling_demand_level": "low",
        "heating_demand_level": "moderate",
        "grid_carbon_intensity_kg_per_kwh": 0.18,
        "recommended_passive_strategies": [
            "Passive solar direct-gain glazing with high-inertia brick/rammed-earth floors",
            "Covered semi-outdoor coworking conservatory capturing mild equatorial sun",
            "Gravity-fed rainwater cisterns paired with native Andean courtyard plantings",
        ],
    },
    "tokyo": {
        "city_key": "tokyo",
        "display_name": "Tokyo, Japan (Synthetic Profile)",
        "aliases": ["tokyo"],
        "climate_zone": "Humid Subtropical (Cfa)",
        "avg_peak_sun_hours_per_day": 3.9,
        "annual_rainfall_mm": 1530.0,
        "cooling_demand_level": "high",
        "heating_demand_level": "moderate",
        "grid_carbon_intensity_kg_per_kwh": 0.45,
        "recommended_passive_strategies": [
            "Compact modular mass-timber frame with deep eaves (engawa) shading",
            "Stack-effect central atrium pulling humid summer air upward",
            "Rainwater retention roof tanks mitigating urban stormwater runoff",
        ],
    },
}


def find_synthetic_climate_profile(city_name: str) -> dict[str, Any] | None:
    """Resolve a user-supplied city name against the synthetic climate catalog."""
    normalized = city_name.strip().lower().replace("-", " ").replace("_", " ")
    if not normalized:
        return None

    direct_key = normalized.replace(" ", "_")
    if direct_key in SYNTHETIC_CLIMATE_PROFILES:
        return SYNTHETIC_CLIMATE_PROFILES[direct_key]

    for profile in SYNTHETIC_CLIMATE_PROFILES.values():
        aliases = [a.lower() for a in profile.get("aliases", [])]
        if normalized in aliases or any(alias in normalized for alias in aliases):
            return profile
    return None
