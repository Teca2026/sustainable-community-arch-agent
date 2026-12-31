"""Spatial & community amenity allocation calculator with guided constraint recovery."""

from __future__ import annotations

import math
from typing import Any

from pydantic import ValidationError

from eco_arch_agent.schemas.architecture import (
    SpaceAllocationInput,
    SpaceAllocationOutput,
    ToolErrorResponse,
)

MIN_LIVABLE_SQM_PER_RESIDENT = 18.0
CIRCULATION_AND_CORE_RATIO = 0.18
USABLE_ROOF_FRACTION = 0.78
COWORKING_SQM_PER_RESIDENT = 1.6
COWORKING_SQM_PER_SEAT = 6.5
LAUNDRY_RESIDENTS_PER_PAIR = 14
LAUNDRY_SQM_PER_PAIR = 8.5


def calculate_community_space_allocation(
    lot_area_sqm: float,
    floors: int,
    target_residents: int,
    lot_coverage_ratio: float = 0.60,
    green_space_target_pct: float = 0.35,
    include_coworking: bool = True,
    include_shared_laundry: bool = True,
    rooftop_garden_share: float = 0.40,
) -> dict[str, Any]:
    """Calculate floor-area allocation for green spaces, shared coworking, shared laundry, and housing.

    Balances lot footprint, ground-level social courtyard, communal workspaces, centralized
    laundry facilities, rooftop gardens, and remaining unshaded rooftop area for solar PV.
    Validates livability (>= 18 sqm net residential area per resident) and flags rooftop
    space conflicts between solar PV panels and rooftop gardens.

    Args:
        lot_area_sqm: Total parcel area in square meters (must be > 100 and <= 500,000).
        floors: Number of above-ground building stories (integer from 1 to 15).
        target_residents: Target number of residents housed in the building (4 to 2000).
        lot_coverage_ratio: Fraction of lot covered by the building footprint (0.25 to 0.80).
            Lower values create larger ground-level green courtyards. Defaults to 0.60.
        green_space_target_pct: Target combined green space (ground courtyard + rooftop garden)
            expressed as a fraction of total lot area (0.15 to 0.85). Defaults to 0.35.
        include_coworking: Whether to allocate a daylit shared coworking hub. Defaults to True.
        include_shared_laundry: Whether to allocate a centralized shared heat-pump laundry
            facility supporting greywater recovery. Defaults to True.
        rooftop_garden_share: Fraction of usable rooftop dedicated to a communal garden
            (0.0 to 0.85), leaving the remainder for rooftop solar PV. Defaults to 0.40.

    Returns:
        A validated JSON dictionary with exact square-meter allocations, coworking seat count,
        shared laundry machine pairs, achieved green-space ratio, rooftop solar availability,
        social interaction score (0-100), and any rooftop conflict warnings. If livability
        constraints fail, returns a guided error dict with exact minimum floors required.
    """
    try:
        params = SpaceAllocationInput(
            lot_area_sqm=lot_area_sqm,
            floors=floors,
            target_residents=target_residents,
            lot_coverage_ratio=lot_coverage_ratio,
            green_space_target_pct=green_space_target_pct,
            include_coworking=include_coworking,
            include_shared_laundry=include_shared_laundry,
            rooftop_garden_share=rooftop_garden_share,
        )
    except ValidationError as exc:
        err = exc.errors()[0]
        field_name = ".".join(str(p) for p in err.get("loc", []))
        return ToolErrorResponse(
            error_code="INVALID_SPACE_ALLOCATION_PARAMETERS",
            message=f"Parameter '{field_name}' failed schema validation: {err['msg']}",
            recovery_instructions=(
                "Correct the out-of-range parameter (lot_area_sqm: 100-500000, floors: 1-15, "
                "target_residents: 4-2000, lot_coverage_ratio: 0.25-0.80, "
                "green_space_target_pct: 0.15-0.85, rooftop_garden_share: 0.0-0.85) "
                "and call calculate_community_space_allocation again."
            ),
        ).model_dump()

    footprint_sqm = round(params.lot_area_sqm * params.lot_coverage_ratio, 2)
    gross_floor_area = round(footprint_sqm * params.floors, 2)
    circulation_sqm = round(gross_floor_area * CIRCULATION_AND_CORE_RATIO, 2)

    if params.include_coworking:
        coworking_area = round(
            max(28.0, params.target_residents * COWORKING_SQM_PER_RESIDENT), 2
        )
        coworking_seats = max(4, int(coworking_area // COWORKING_SQM_PER_SEAT))
    else:
        coworking_area = 0.0
        coworking_seats = 0

    if params.include_shared_laundry:
        laundry_pairs = max(2, math.ceil(params.target_residents / LAUNDRY_RESIDENTS_PER_PAIR))
        laundry_area = round(max(18.0, laundry_pairs * LAUNDRY_SQM_PER_PAIR), 2)
    else:
        laundry_pairs = 0
        laundry_area = 0.0

    residential_area = round(
        gross_floor_area - circulation_sqm - coworking_area - laundry_area, 2
    )
    sqm_per_resident = round(residential_area / params.target_residents, 2)

    if sqm_per_resident < MIN_LIVABLE_SQM_PER_RESIDENT:
        required_net_residential = params.target_residents * MIN_LIVABLE_SQM_PER_RESIDENT
        required_gfa = (required_net_residential + coworking_area + laundry_area) / (
            1.0 - CIRCULATION_AND_CORE_RATIO
        )
        recommended_floors = min(15, math.ceil(required_gfa / max(footprint_sqm, 1.0)))
        max_residents_current = max(
            4,
            int(
                (gross_floor_area * (1.0 - CIRCULATION_AND_CORE_RATIO) - coworking_area - laundry_area)
                // MIN_LIVABLE_SQM_PER_RESIDENT
            ),
        )
        return ToolErrorResponse(
            error_code="INSUFFICIENT_LIVABLE_FLOOR_AREA",
            message=(
                f"Net residential space is {sqm_per_resident} sqm/resident, which is below the "
                f"minimum livability benchmark of {MIN_LIVABLE_SQM_PER_RESIDENT} sqm/resident."
            ),
            recovery_instructions=(
                f"Increase floors to at least {recommended_floors} OR reduce target_residents to "
                f"at most {max_residents_current} (or raise lot_coverage_ratio within 0.80), then "
                "re-call calculate_community_space_allocation."
            ),
            suggested_values={
                "recommended_min_floors": recommended_floors,
                "max_residents_at_current_massing": max_residents_current,
            },
        ).model_dump()

    # Ground green space assumes 80% of unbuilt lot is landscaped permeable courtyard
    # and 20% is pedestrian access / bike paths.
    ground_open_sqm = params.lot_area_sqm - footprint_sqm
    ground_green_sqm = round(ground_open_sqm * 0.80, 2)

    rooftop_usable_sqm = round(footprint_sqm * USABLE_ROOF_FRACTION, 2)
    rooftop_garden_sqm = round(rooftop_usable_sqm * params.rooftop_garden_share, 2)
    rooftop_solar_available_sqm = round(rooftop_usable_sqm - rooftop_garden_sqm, 2)

    total_green_sqm = round(ground_green_sqm + rooftop_garden_sqm, 2)
    achieved_green_ratio = round(total_green_sqm / params.lot_area_sqm, 3)
    green_target_met = achieved_green_ratio >= params.green_space_target_pct

    # Detect rooftop competition when rooftop garden squeezes PV below 3.2 sqm/resident
    rooftop_conflict_warning: str | None = None
    recommended_pv_area_sqm = params.target_residents * 3.2
    if rooftop_solar_available_sqm < recommended_pv_area_sqm and rooftop_garden_sqm > 0:
        rooftop_conflict_warning = (
            f"Rooftop space conflict: solar PV has {rooftop_solar_available_sqm} sqm available "
            f"(< {round(recommended_pv_area_sqm, 1)} sqm ideal for {params.target_residents} residents) "
            f"because {rooftop_garden_sqm} sqm is reserved for rooftop gardens. Consider lowering "
            "rooftop_garden_share or enabling an elevated biosolar roof in "
            "estimate_closed_loop_energy_and_greywater."
        )

    social_score = 45
    if params.include_coworking:
        social_score += 20
    if params.include_shared_laundry:
        social_score += 15
    if green_target_met:
        social_score += 15
    if ground_green_sqm >= params.lot_area_sqm * 0.25:
        social_score += 5
    social_score = min(100, social_score)

    output = SpaceAllocationOutput(
        lot_area_sqm=params.lot_area_sqm,
        floors=params.floors,
        target_residents=params.target_residents,
        building_footprint_sqm=footprint_sqm,
        gross_floor_area_sqm=gross_floor_area,
        residential_area_sqm=residential_area,
        sqm_per_resident=sqm_per_resident,
        circulation_and_core_sqm=circulation_sqm,
        coworking_area_sqm=coworking_area,
        coworking_seats=coworking_seats,
        shared_laundry_area_sqm=laundry_area,
        shared_laundry_machine_pairs=laundry_pairs,
        ground_courtyard_green_sqm=ground_green_sqm,
        rooftop_usable_sqm=rooftop_usable_sqm,
        rooftop_garden_sqm=rooftop_garden_sqm,
        rooftop_solar_available_sqm=rooftop_solar_available_sqm,
        total_green_space_sqm=total_green_sqm,
        achieved_green_space_ratio=achieved_green_ratio,
        green_target_met=green_target_met,
        rooftop_conflict_warning=rooftop_conflict_warning,
        social_interaction_score_100=social_score,
    )
    return output.model_dump()
