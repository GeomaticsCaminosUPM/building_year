"""Zonal aggregation of per-pixel change scores onto building footprints.

Rasterizes *all* building footprints at once into a single "label" raster
(each pixel holds the index of the building that covers it, or 0 for
background) and then summarizes the change-score raster per label using
vectorized NumPy/pandas grouping. This scales to studies with tens of
thousands of buildings: a naive per-building loop that re-rasterizes and
re-masks the full raster for every building (an ``O(n_buildings x
n_pixels)`` operation) becomes impractically slow past a few thousand
buildings, whereas rasterizing once and grouping is ``O(n_pixels +
n_valid_pixels log n_valid_pixels)`` regardless of how many buildings there
are.

Small buildings that only partially cover a Landsat/Sentinel-2 pixel are
still processed (their valid/changed pixel counts will simply be small),
and a ``mixed_pixel_flag`` is raised whenever a building's area is smaller
than a single pixel of the raster's resolution, so downstream confidence
calculations can discount that evidence.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
from rasterio.features import rasterize


def aggregate_change_score_per_building(
    footprints: gpd.GeoDataFrame,
    change_score: xr.Dataset,
    raster_crs_epsg: int,
    pixel_size_m: float,
) -> pd.DataFrame:
    """Summarize a change-score raster within each building footprint.

    Args:
        footprints: Building footprints with a ``building_id`` column, in
            EPSG:4326.
        change_score: Output of
            :func:`building_year.changes.scoring.combined_change_score`,
            with ``x``/``y`` dimensions and a CRS matching
            ``raster_crs_epsg``.
        raster_crs_epsg: EPSG code of the projected CRS of ``change_score``.
        pixel_size_m: Pixel size in meters of ``change_score``, used to
            flag buildings smaller than one pixel.

    Returns:
        A DataFrame indexed like ``footprints`` with columns:
        ``valid_pixel_count``, ``valid_fraction``, ``changed_pixel_count``,
        ``rs_changedPixelFraction``, ``maximum_change_score``,
        ``mean_change_score``, ``percentile_95_change_score``,
        ``supporting_index_count``, ``mixed_pixel_flag``.
    """
    footprints_proj = footprints.to_crs(epsg=raster_crs_epsg)

    x_coords = change_score["x"].values
    y_coords = change_score["y"].values
    resolution_x = abs(float(x_coords[1] - x_coords[0])) if len(x_coords) > 1 else pixel_size_m
    resolution_y = abs(float(y_coords[1] - y_coords[0])) if len(y_coords) > 1 else pixel_size_m
    transform = _affine_from_coords(x_coords, y_coords, resolution_x, resolution_y)
    out_shape = (len(y_coords), len(x_coords))

    n_buildings = len(footprints_proj)
    # Label 0 means "no building"; building i is labeled i + 1 so 0 stays free.
    shapes = ((geom, i + 1) for i, geom in enumerate(footprints_proj.geometry))
    labels = rasterize(
        shapes,
        out_shape=out_shape,
        transform=transform,
        fill=0,
        all_touched=True,
        dtype="int32",
    )

    # "Inside" pixel counts per building (regardless of data validity), used
    # as the denominator for valid_fraction; index 0 is the background bin.
    inside_counts_with_bg = np.bincount(labels.ravel(), minlength=n_buildings + 1)
    inside_counts = inside_counts_with_bg[1:]

    score = change_score["combined_score"].values.ravel()
    changed = change_score["change_flag"].values.ravel()
    support = change_score["supporting_index_count"].values.ravel()
    flat_labels = labels.ravel()

    valid = np.isfinite(score) & (flat_labels > 0)
    valid_labels = flat_labels[valid]

    valid_counts = np.zeros(n_buildings, dtype="int64")
    changed_counts = np.zeros(n_buildings, dtype="int64")
    max_score = np.full(n_buildings, np.nan)
    mean_score = np.full(n_buildings, np.nan)
    p95_score = np.full(n_buildings, np.nan)
    max_support = np.zeros(n_buildings, dtype="int64")

    if valid_labels.size > 0:
        stats = pd.DataFrame(
            {
                "label": valid_labels,
                "score": score[valid],
                "changed": changed[valid],
                "support": support[valid],
            }
        )
        grouped = stats.groupby("label")
        counts = grouped.size()
        changed_sum = grouped["changed"].sum()
        score_max = grouped["score"].max()
        score_mean = grouped["score"].mean()
        score_p95 = grouped["score"].quantile(0.95)
        support_max = grouped["support"].max()

        idx = counts.index.to_numpy() - 1  # back to 0-based building index
        valid_counts[idx] = counts.to_numpy()
        changed_counts[idx] = changed_sum.to_numpy()
        max_score[idx] = score_max.to_numpy()
        mean_score[idx] = score_mean.to_numpy()
        p95_score[idx] = score_p95.to_numpy()
        max_support[idx] = support_max.to_numpy()

    with np.errstate(invalid="ignore", divide="ignore"):
        valid_fraction = np.where(inside_counts > 0, valid_counts / np.maximum(inside_counts, 1), 0.0)
        changed_fraction = np.where(valid_counts > 0, changed_counts / np.maximum(valid_counts, 1), np.nan)

    result = pd.DataFrame(
        {
            "valid_pixel_count": valid_counts,
            "valid_fraction": valid_fraction,
            "changed_pixel_count": changed_counts,
            "rs_changedPixelFraction": changed_fraction,
            "maximum_change_score": max_score,
            "mean_change_score": mean_score,
            "percentile_95_change_score": p95_score,
            "supporting_index_count": max_support,
            "mixed_pixel_flag": (footprints_proj.geometry.area < (pixel_size_m**2)).to_numpy(),
        },
        index=footprints.index,
    )
    return result


def _affine_from_coords(x_coords: np.ndarray, y_coords: np.ndarray, res_x: float, res_y: float):
    """Build a rasterio Affine transform from coordinate arrays.

    Args:
        x_coords: 1D array of pixel-center x coordinates, ascending.
        y_coords: 1D array of pixel-center y coordinates, typically
            descending (north-up raster).
        res_x: Pixel size along x.
        res_y: Pixel size along y.

    Returns:
        A :class:`affine.Affine` transform describing the raster grid.
    """
    from affine import Affine

    origin_x = x_coords[0] - res_x / 2.0
    origin_y = y_coords[0] + res_y / 2.0
    y_step = -res_y if y_coords[0] > (y_coords[-1] if len(y_coords) > 1 else y_coords[0]) else res_y
    return Affine(res_x, 0.0, origin_x, 0.0, y_step, origin_y)
