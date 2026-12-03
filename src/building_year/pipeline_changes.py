"""Change detection orchestration: imagery to per-building change results.

Chains together the modules in :mod:`building_year.imagery`,
:mod:`building_year.indices` and :mod:`building_year.changes` into the full
annual-time-series change detection procedure: search Landsat and
Sentinel-2 scenes, build cloud-masked annual composites on a common 30 m
grid, compute spectral indices, difference consecutive years, score and
aggregate changes per building, then select a most-likely change year and
change type for every building.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry.base import BaseGeometry

from building_year.changes.aggregate import aggregate_change_score_per_building
from building_year.changes.difference import annual_index_differences
from building_year.changes.scoring import combined_change_score
from building_year.changes.typing import ChangeTypeInputs, classify_change_type
from building_year.changes.year_selection import select_change_year
from building_year.crs import estimate_utm_epsg
from building_year.imagery.composites import build_annual_composites
from building_year.imagery.landsat import LANDSAT_BAND_MAP, search_landsat_items
from building_year.imagery.sentinel2 import SENTINEL2_BAND_MAP, search_sentinel2_items
from building_year.imagery.stac_client import open_planetary_computer_catalog
from building_year.indices.compute import compute_indices
from building_year.logging_utils import get_logger

logger = get_logger(__name__)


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
    utm_epsg = estimate_utm_epsg(aoi_geometry_wgs84)

    catalog = open_planetary_computer_catalog()
    landsat_items = search_landsat_items(
        catalog, aoi_geometry_wgs84, start_year, end_year, max_cloud_cover_landsat
    )
    sentinel2_items = search_sentinel2_items(
        catalog, aoi_geometry_wgs84, start_year, end_year, max_cloud_cover_sentinel2
    )

    landsat_composites = build_annual_composites(
        landsat_items, LANDSAT_BAND_MAP, aoi_geometry_wgs84, landsat_resolution_m, utm_epsg, "landsat"
    )
    sentinel2_composites = build_annual_composites(
        sentinel2_items, SENTINEL2_BAND_MAP, aoi_geometry_wgs84, landsat_resolution_m, utm_epsg, "sentinel2"
    )

    combined_composites = dict(landsat_composites)
    for year, composite in sentinel2_composites.items():
        if year not in combined_composites:
            combined_composites[year] = composite

    if not combined_composites:
        logger.warning("No usable imagery found; skipping change detection")
        return _empty_change_columns(result)

    indices_by_year = {year: compute_indices(composite) for year, composite in combined_composites.items()}
    intervals = annual_index_differences(indices_by_year)

    if not intervals:
        logger.warning("Fewer than two valid years available; change year cannot be resolved")
        return _empty_change_columns(result, status="interval_only")

    flags_by_year: dict = {}
    per_building_series: dict = {building_id: {"years": [], "scores": [], "fractions": [], "ui_pairs": []} for building_id in result["building_id"]}

    for interval in intervals:
        score_ds = combined_change_score(interval)
        flags_by_year[interval.year_end] = (score_ds["change_flag"].values, score_ds["change_flag"])
        agg = aggregate_change_score_per_building(result, score_ds, utm_epsg, landsat_resolution_m)
        ui_before = indices_by_year[interval.year_start]["UI"]
        ui_after = indices_by_year[interval.year_end]["UI"]

        for idx, building_id in zip(result.index, result["building_id"]):
            series = per_building_series[building_id]
            series["years"].append(interval.year_end)
            series["scores"].append(agg.loc[idx, "percentile_95_change_score"])
            series["fractions"].append(agg.loc[idx, "rs_changedPixelFraction"])
            series["ui_pairs"].append((float(np.nanmean(ui_before.values)), float(np.nanmean(ui_after.values))))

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
        if selection.change_year is not None and series["years"]:
            match_idx = series["years"].index(selection.change_year)
            ui_before, ui_after = series["ui_pairs"][match_idx]

        change_type = classify_change_type(
            ChangeTypeInputs(
                change_detected=selection.change_detected,
                ui_before=ui_before,
                ui_after=ui_after,
                supporting_index_count=2 if selection.change_detected else 0,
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
                "rs_changeDetected": selection.change_detected,
                "rs_changeYear": selection.change_year,
                "rs_changeYears": all_candidate_years,
                "rs_changeYearStatus": selection.change_year_status,
                "rs_changeIntervalStart": selection.change_interval_start,
                "rs_changeIntervalEnd": selection.change_interval_end,
                "rs_changeYearUncertainty": selection.change_year_uncertainty,
                "rs_changeConfidence": selection.change_confidence,
                "rs_changeTypeProbable": change_type,
                "rs_changedPixelFraction": series["fractions"][-1] if series["fractions"] else np.nan,
            }
        )

    if change_raster_path is not None:
        from building_year.rasters.year_raster import write_last_change_raster

        write_last_change_raster(flags_by_year, change_raster_path, utm_epsg)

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
