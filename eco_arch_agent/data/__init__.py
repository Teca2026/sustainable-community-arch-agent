"""Strictly synthetic domain datasets for climate profiles and green-building guidelines."""

from .climate_profiles import SYNTHETIC_CLIMATE_PROFILES, find_synthetic_climate_profile
from .green_standards import SYNTHETIC_GREEN_STANDARDS

__all__ = [
    "SYNTHETIC_CLIMATE_PROFILES",
    "SYNTHETIC_GREEN_STANDARDS",
    "find_synthetic_climate_profile",
]
