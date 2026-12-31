"""Change detection orchestration: imagery to per-building change results.

``pyremotesensing`` searches Landsat and Sentinel-2 scenes, builds cloud-masked annual composites on a common
30 m grid, computes spectral indices, differences consecutive years, scores the change per pixel and per
building and selects the change year. This module chains these steps and types the change of each building.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyremotesensing.catalog import open_catalog, search_items, seasonal_ranges
from pyremotesensing.change import (
    annual_differences,
    change_per_polygon,
    change_score,
    last_change_year,
    select_change_year,
)
from pyremotesensing.imagery import LANDSAT, SENTINEL2
from pyremotesensing.imagery.series import annual_composites
from pyremotesensing.indices import compute_indices
from pyremotesensing.raster import Grid, transform_from_centers, utm_epsg, write_geotiff
from pystac_client.exceptions import APIError
from rasterio.crs import CRS
from shapely.geometry.base import BaseGeometry

from building_year.changes.typing import ChangeTypeInputs, classify_change_type
from building_year.logging_utils import get_logger

logger = get_logger(__name__)

#: Bands of the composites. ``nir`` of Sentinel-2 is B8A, the narrow band closest to Landsat.
BANDS = ("green", "red", "nir", "swir1", "swir2")
#: Indices compared between years.
INDICES = ("mndwi", "ui", "vrnir_bi", "vgnir_bi")


def _composites(catalog, sensor, area, years, max_cloud_cover, resolution_m, epsg) -> dict:
    """Annual composites of one sensor."""
    items = search_items(
        catalog, sensor.collection, area, seasonal_ranges(*years), max_cloud_cover,
        required_assets=[*(sensor.asset(b) for b in BANDS), sensor.mask_band],
        excluded_platforms=sensor.excluded_platforms,
    )
    logger.info("Found %d usable %s scenes", len(items), sensor.name)
    return annual_composites(items, sensor, area, BANDS, resolution_m, epsg)


def detect_changes(
    footprints: gpd.GeoDataFrame,
    aoi_geometry_wgs84: BaseGeometry,
    cache_dir: str | Path,
    start_year: int | None = None,
    end_year: int | None = None,
    landsat_resolution_m: float = 30.0,
    max_cloud_cover_landsat: float = 30.0,
    max_cloud_cover_sentinel2: float = 20.0,
    minimum_changed_pixel_fraction: float = 0.10,
    minimum_persistent_years: int = 2,
    change_raster_path: str | Path | None = None,
) -> gpd.GeoDataFrame:
    """Detect building-level changes from an annual Landsat+Sentinel-2 series.

    Args:
        footprints: Building footprints in EPSG:4326 with a ``building_id``
            column.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        cache_dir: Directory used to cache intermediate downloads (unused
            directly here, kept for interface symmetry with
            :func:`building_year.pipeline_urbanization.estimate_first_urbanization`).
        start_year: First year of the search window. Defaults to 1990.
        end_year: Last year of the search window. Defaults to the current year.
        landsat_resolution_m: Pixel size of the common annual grid.
        max_cloud_cover_landsat: Maximum scene cloud cover percentage for Landsat.
        max_cloud_cover_sentinel2: Maximum scene cloud cover percentage for Sentinel-2.
        minimum_changed_pixel_fraction: Minimum changed-pixel fraction per
            building/interval to count as a change candidate.
        minimum_persistent_years: Minimum number of following intervals
            that must also show change evidence.
        change_raster_path: Optional GeoTIFF to write with the latest flagged year per pixel (input of
            :func:`building_year.rasters.year_raster.year_raster`).

    Returns:
        A copy of ``footprints`` with added columns: ``rs_changeDetected``,
        ``rs_changeYear``, ``rs_changeYears`` (list of all candidate years),
        ``rs_changeYearStatus``, ``rs_changeIntervalStart``,
        ``rs_changeIntervalEnd``, ``rs_changeYearUncertainty``,
        ``rs_changeConfidence``, ``rs_changeTypeProbable``,
        ``rs_changedPixelFraction``, ``rs_firstObservationYear``,
        ``rs_lastObservationYear``.
    """
    del cache_dir  # reserved for future on-disk scene caching
    result = footprints.copy()
    start_year = start_year or 1990
    end_year = end_year or date.today().year
    epsg = utm_epsg(aoi_geometry_wgs84)

    years = (start_year, end_year)
    try:
        catalog = open_catalog()
        landsat_composites = _composites(
            catalog, LANDSAT, aoi_geometry_wgs84, years, max_cloud_cover_landsat, landsat_resolution_m, epsg
        )
        sentinel2_composites = _composites(
            catalog, SENTINEL2, aoi_geometry_wgs84, years, max_cloud_cover_sentinel2, landsat_resolution_m, epsg
        )
    except APIError as exc:
        logger.warning("The image server does not answer (%s); changes are unknown", exc)
        return _empty_change_columns(result, status="no_imagery")

    combined_composites = dict(landsat_composites)
    for year, composite in sentinel2_composites.items():
        if year not in combined_composites:
            combined_composites[year] = composite

    if not combined_composites:
        logger.warning("No usable imagery found; skipping change detection")
        return _empty_change_columns(result)

    indices_by_year = {
        year: compute_indices({b: composite[b].values for b in BANDS}, INDICES, clip=True)
        for year, composite in combined_composites.items()
    }
    intervals = annual_differences(indices_by_year)
    if not intervals:
        logger.warning("Fewer than two valid years available; change year cannot be resolved")
        return _empty_change_columns(result, status="interval_only")

    first = combined_composites[min(combined_composites)]
    x, y = first["x"].values, first["y"].values
    grid = Grid(CRS.from_epsg(epsg), transform_from_centers(x, y, landsat_resolution_m), len(x), len(y))

    flags_by_year: dict[int, np.ndarray] = {}
    per_building_series: dict = {building_id: {"years": [], "scores": [], "fractions": [], "ui_pairs": []} for building_id in result["building_id"]}

    for interval in intervals:
        score = change_score(interval)
        flags_by_year[interval.year_end] = score["change_flag"]
        agg = change_per_polygon(result, score, grid)
        ui_before = indices_by_year[interval.year_start]["ui"]
        ui_after = indices_by_year[interval.year_end]["ui"]

        for idx, building_id in zip(result.index, result["building_id"]):
            series = per_building_series[building_id]
            series["years"].append(interval.year_end)
            series["scores"].append(agg.loc[idx, "percentile_95_change_score"])
            series["fractions"].append(agg.loc[idx, "changed_pixel_fraction"])
            series["ui_pairs"].append((float(np.nanmean(ui_before)), float(np.nanmean(ui_after))))

    change_records = []
    for building_id, series in per_building_series.items():
        selection = select_change_year(
            series["years"],
            series["scores"],
            series["fractions"],
            minimum_changed_pixel_fraction,
            minimum_persistent_years,
        )
        ui_before, ui_after = (None, None)
        if selection.year is not None and series["years"]:
            match_idx = series["years"].index(selection.year)
            ui_before, ui_after = series["ui_pairs"][match_idx]

        change_type = classify_change_type(
            ChangeTypeInputs(
                change_detected=selection.detected,
                ui_before=ui_before,
                ui_after=ui_after,
                supporting_index_count=2 if selection.detected else 0,
                valid_pixel_count=1 if series["years"] else 0,
            )
        )
        all_candidate_years = [
            y
            for y, f in zip(series["years"], series["fractions"])
            if f is not None and not np.isnan(f) and f >= minimum_changed_pixel_fraction
        ]

        change_records.append(
            {
                "building_id": building_id,
                "rs_changeDetected": selection.detected,
                "rs_changeYear": selection.year,
                "rs_changeYears": all_candidate_years,
                "rs_changeYearStatus": selection.status,
                "rs_changeIntervalStart": selection.interval_start,
                "rs_changeIntervalEnd": selection.interval_end,
                "rs_changeYearUncertainty": selection.uncertainty,
                "rs_changeConfidence": selection.confidence,
                "rs_changeTypeProbable": change_type,
                "rs_changedPixelFraction": series["fractions"][-1] if series["fractions"] else np.nan,
            }
        )

    if change_raster_path is not None:
        write_geotiff(change_raster_path, last_change_year(flags_by_year), grid.transform, grid.crs, nodata=0)

    changes_df = pd.DataFrame(change_records).set_index(result.index)
    for column in changes_df.columns:
        if column == "building_id":
            continue
        result[column] = changes_df[column]

    result["rs_firstObservationYear"] = min(combined_composites)
    result["rs_lastObservationYear"] = max(combined_composites)
    logger.info(
        "Change detection complete: %d/%d buildings flagged change_detected=True",
        int((result["rs_changeDetected"] == True).sum()),  # noqa: E712
        len(result),
    )
    return result


def _empty_change_columns(footprints: gpd.GeoDataFrame, status: str = "no_change") -> gpd.GeoDataFrame:
    """Attach empty/default change-detection columns when imagery is unavailable.

    Args:
        footprints: Building footprints to attach columns to.
        status: Value to use for ``rs_changeYearStatus``.

    Returns:
        A copy of ``footprints`` with all change-related columns present
        but set to null/default "no evidence" values.
    """
    result = footprints.copy()
    result["rs_changeDetected"] = None
    result["rs_changeYear"] = np.nan
    result["rs_changeYears"] = [[] for _ in range(len(result))]
    result["rs_changeYearStatus"] = status
    result["rs_changeIntervalStart"] = np.nan
    result["rs_changeIntervalEnd"] = np.nan
    result["rs_changeYearUncertainty"] = np.nan
    result["rs_changeConfidence"] = 0.0
    result["rs_changeTypeProbable"] = "insufficient_data"
    result["rs_changedPixelFraction"] = np.nan
    result["rs_firstObservationYear"] = np.nan
    result["rs_lastObservationYear"] = np.nan
    return result
