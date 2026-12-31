"""First-urbanization estimation from WSF Evolution and GHSL.

Orchestrates the two independent raster products described in
:mod:`building_year.rasters.products`: each product cropped to the area
of interest, sample it at every building's representative point, and
attach the results as separate columns. The two estimates are kept
independent, as required by the reference methodology: this module never
silently substitutes one for the other, and only computes an optional,
clearly labeled ``rs_firstConstructionConsensus`` diagnostic when both
sources agree within a configurable tolerance.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyremotesensing.raster import read_stack
from pyremotesensing.zonal import sample_at_polygons
from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger
from building_year.rasters.products import (
    GHSL_BUILT_FRACTION_THRESHOLD,
    WSF_NODATA_VALUE,
    WSF_VALID_END_YEAR,
    WSF_VALID_START_YEAR,
    cell_area_m2,
    download_ghsl_epochs,
    download_wsf_evolution,
)

logger = get_logger(__name__)

#: Agreement bands between WSF and GHSL first-construction estimates (years).
_AGREEMENT_STRONG_MAX_DIFF = 5
_AGREEMENT_MODERATE_MAX_DIFF = 10


def _period_label(epoch: int) -> str:
    """Format a GHSL epoch year as a 5-year period label.

    Args:
        epoch: Epoch year, e.g. ``1990``.

    Returns:
        A label such as ``"1990_1995"``.
    """
    return f"{epoch}_{epoch + 5}"


def _sample(footprints: gpd.GeoDataFrame, raster_path: Path) -> pd.DataFrame:
    """Value of a raster at each building, ``valid`` False on NoData."""
    stack, grid, nodata = read_stack(raster_path)
    # NoData stays a number while sampling, so a building is not moved to a neighbouring pixel
    sample = sample_at_polygons(footprints, stack[0], grid)
    values = sample["value"]
    valid = values.notna() if nodata is None else values.notna() & (values != nodata)
    return pd.DataFrame({
        "pixel_value": values.where(valid), "valid": valid, "sampling_method": sample["sampling_method"],
    })


def estimate_first_urbanization(
    footprints: gpd.GeoDataFrame,
    aoi_geometry_wgs84: BaseGeometry,
    cache_dir: str | Path,
    overwrite: bool = False,
) -> gpd.GeoDataFrame:
    """Attach WSF- and GHSL-based first-urbanization estimates to buildings.

    Args:
        footprints: Building footprints in EPSG:4326 with a ``building_id``
            column.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        cache_dir: Directory used to cache downloaded/cropped rasters.
        overwrite: Force re-download even if cached rasters exist.

    Returns:
        A copy of ``footprints`` with added columns: ``wsf_firstConstructionYear``,
        ``wsf_valid``, ``wsf_samplingMethod``, ``ghsl_firstConstructionYear``,
        ``ghsl_firstPeriod``, ``ghsl_valid``, ``ghsl_samplingMethod``,
        ``rs_firstConstructionDifference``, ``rs_constructionDateAgreement``,
        ``rs_firstConstructionConsensus``, ``rs_firstConstructionYear``
        (the field used by the map: WSF if valid, else GHSL).
    """
    cache_dir = Path(cache_dir)
    result = footprints.copy()

    wsf_path = download_wsf_evolution(aoi_geometry_wgs84, cache_dir, overwrite=overwrite)
    if wsf_path is not None:
        wsf_sample = _sample(footprints, wsf_path)
        in_range = wsf_sample["pixel_value"].between(WSF_VALID_START_YEAR, WSF_VALID_END_YEAR)
        wsf_sample["valid"] &= in_range & (wsf_sample["pixel_value"] != WSF_NODATA_VALUE)
        wsf_sample["pixel_value"] = wsf_sample["pixel_value"].where(wsf_sample["valid"])
        result["wsf_firstConstructionYear"] = wsf_sample["pixel_value"]
        result["wsf_valid"] = wsf_sample["valid"]
        result["wsf_samplingMethod"] = wsf_sample["sampling_method"]
    else:
        logger.warning("WSF Evolution unavailable; leaving first_construction_wsf empty")
        result["wsf_firstConstructionYear"] = np.nan
        result["wsf_valid"] = False
        result["wsf_samplingMethod"] = "none"

    ghsl_paths = download_ghsl_epochs(aoi_geometry_wgs84, cache_dir, overwrite=overwrite)
    if ghsl_paths:
        first_epoch = np.full(len(footprints), np.nan)
        first_period = np.array([None] * len(footprints), dtype=object)
        ghsl_valid = np.zeros(len(footprints), dtype=bool)
        for epoch in sorted(ghsl_paths):
            sample = _sample(footprints, ghsl_paths[epoch])
            threshold_m2 = cell_area_m2(ghsl_paths[epoch]) * GHSL_BUILT_FRACTION_THRESHOLD
            is_built = sample["valid"].to_numpy() & (sample["pixel_value"].to_numpy() > threshold_m2)
            newly_detected = is_built & np.isnan(first_epoch)
            first_epoch[newly_detected] = epoch
            first_period[newly_detected] = _period_label(epoch)
            ghsl_valid |= sample["valid"].to_numpy()
        result["ghsl_firstConstructionYear"] = first_epoch
        result["ghsl_firstPeriod"] = first_period
        result["ghsl_valid"] = ghsl_valid
        result["ghsl_samplingMethod"] = "centroid"
    else:
        logger.warning("GHSL unavailable; leaving first_construction_ghsl empty")
        result["ghsl_firstConstructionYear"] = np.nan
        result["ghsl_firstPeriod"] = None
        result["ghsl_valid"] = False
        result["ghsl_samplingMethod"] = "none"

    result["rs_firstConstructionDifference"] = np.nan
    result["rs_constructionDateAgreement"] = "unavailable"
    result["rs_firstConstructionConsensus"] = np.nan

    both_valid = result["wsf_firstConstructionYear"].notna() & result["ghsl_firstConstructionYear"].notna()
    diff = (result.loc[both_valid, "wsf_firstConstructionYear"] - result.loc[both_valid, "ghsl_firstConstructionYear"]).abs()
    result.loc[both_valid, "rs_firstConstructionDifference"] = diff

    agreement = np.select(
        [diff <= _AGREEMENT_STRONG_MAX_DIFF, diff <= _AGREEMENT_MODERATE_MAX_DIFF],
        ["strong", "moderate"],
        default="weak",
    )
    result.loc[both_valid, "rs_constructionDateAgreement"] = agreement

    strong_or_moderate = both_valid.copy()
    strong_or_moderate.loc[both_valid] = diff <= _AGREEMENT_MODERATE_MAX_DIFF
    result.loc[strong_or_moderate, "rs_firstConstructionConsensus"] = result.loc[
        strong_or_moderate, ["wsf_firstConstructionYear", "ghsl_firstConstructionYear"]
    ].min(axis=1)

    result["rs_firstConstructionYear"] = result["wsf_firstConstructionYear"]
    fallback = result["rs_firstConstructionYear"].isna() & result["ghsl_firstConstructionYear"].notna()
    result.loc[fallback, "rs_firstConstructionYear"] = result.loc[fallback, "ghsl_firstConstructionYear"]

    logger.info(
        "First-urbanization estimation complete: %d/%d buildings with a WSF year, %d/%d with a GHSL year",
        int(result["wsf_valid"].sum()),
        len(result),
        int(result["ghsl_valid"].sum()),
        len(result),
    )
    return result
