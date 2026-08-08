"""Pipeline configuration.

A single small dataclass gathers the options a user of the package is
expected to actually vary: which product(s) to compute (first
urbanization, changes, or both), the AOI buffer, the resolution used for
the imagery time series, and the year range searched for change detection.
Everything else (URLs, band maps, index formulas, thresholds) lives as
documented module-level constants next to the code that uses them, per the
"do not invent a bloated central config" preference of this project.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AssignMode = Literal["first_urbanization", "changes", "both"]


@dataclass
class PipelineConfig:
    """User-facing configuration for a building-year assignment run.

    Attributes:
        assign: Which product(s) to compute for every building.
        buffer_m: Metric buffer, in meters, applied around the convex hull
            of the input footprints to define the area of interest.
        start_year: First year searched for Landsat/Sentinel-2 imagery.
            If ``None``, defaults to 1990 (typical earliest usable Landsat
            5 coverage in most regions).
        end_year: Last year searched for imagery. If ``None``, defaults to
            the current year.
        landsat_resolution_m: Pixel size of the common annual-composite
            grid used for the cross-sensor change time series.
        sentinel2_diagnostic_resolution_m: Pixel size of the Sentinel-2-only
            diagnostic branch kept at native resolution for recent years.
        max_cloud_cover_landsat: Maximum scene cloud cover percentage
            accepted for Landsat.
        max_cloud_cover_sentinel2: Maximum scene cloud cover percentage
            accepted for Sentinel-2.
        minimum_changed_pixel_fraction: Minimum fraction of a building's
            pixels that must be flagged as changed for a year to be a
            change candidate.
        minimum_persistent_years: Minimum number of subsequent intervals
            required for a change to be considered persistent.
        overwrite: Force re-download of cached raster products.
    """

    assign: AssignMode = "both"
    buffer_m: float = 300.0
    start_year: int | None = None
    end_year: int | None = None
    landsat_resolution_m: float = 30.0
    sentinel2_diagnostic_resolution_m: float = 10.0
    max_cloud_cover_landsat: float = 30.0
    max_cloud_cover_sentinel2: float = 20.0
    minimum_changed_pixel_fraction: float = 0.10
    minimum_persistent_years: int = 2
    overwrite: bool = False
