"""Strict Pydantic v2 JSON schemas for all tool inputs, tool outputs, and feasibility briefs."""

from .architecture import (
    ClimateLookupInput,
    ClimateProfileOutput,
    EnergyGreywaterInput,
    EnergyGreywaterOutput,
    FeasibilityBriefExportInput,
    FeasibilityBriefExportOutput,
    FeasibilityExecutiveSummary,
    SpaceAllocationInput,
    SpaceAllocationOutput,
    StandardGuidelineHit,
    StandardsSearchInput,
    StandardsSearchOutput,
    ToolErrorResponse,
    export_all_json_schemas,
)

__all__ = [
    "ClimateLookupInput",
    "ClimateProfileOutput",
    "EnergyGreywaterInput",
    "EnergyGreywaterOutput",
    "FeasibilityBriefExportInput",
    "FeasibilityBriefExportOutput",
    "FeasibilityExecutiveSummary",
    "SpaceAllocationInput",
    "SpaceAllocationOutput",
    "StandardGuidelineHit",
    "StandardsSearchInput",
    "StandardsSearchOutput",
    "ToolErrorResponse",
    "export_all_json_schemas",
]
