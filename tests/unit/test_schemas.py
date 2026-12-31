"""Unit tests verifying strict Pydantic v2 JSON schemas and argument constraints."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from eco_arch_agent.schemas.architecture import (
    ClimateLookupInput,
    SpaceAllocationInput,
    export_all_json_schemas,
)


def test_export_all_json_schemas_contains_core_contracts() -> None:
    schemas = export_all_json_schemas()
    expected = {
        "ClimateLookupInput",
        "ClimateProfileOutput",
        "SpaceAllocationInput",
        "SpaceAllocationOutput",
        "EnergyGreywaterInput",
        "EnergyGreywaterOutput",
        "StandardsSearchInput",
        "StandardsSearchOutput",
        "FeasibilityBriefExportInput",
        "FeasibilityBriefExportOutput",
        "FeasibilityExecutiveSummary",
        "ToolErrorResponse",
    }
    assert expected.issubset(schemas.keys())
    for name, schema in schemas.items():
        assert schema.get("type") == "object", f"{name} must be a JSON Schema object"
        assert schema.get("additionalProperties") is False, f"{name} must forbid extra keys"


def test_strict_schema_forbids_hallucinated_fields() -> None:
    with pytest.raises(ValidationError):
        ClimateLookupInput(city_name="Lisbon", hallucinated_param="bad")  # type: ignore[call-arg]


def test_space_allocation_enforces_physical_bounds() -> None:
    with pytest.raises(ValidationError):
        SpaceAllocationInput(lot_area_sqm=50, floors=3, target_residents=20)
    with pytest.raises(ValidationError):
        SpaceAllocationInput(lot_area_sqm=1200, floors=0, target_residents=20)
