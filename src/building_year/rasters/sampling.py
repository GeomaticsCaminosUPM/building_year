"""Per-building sampling of first-urbanization rasters (WSF and GHSL).

Both products are sampled the same way: the representative point of each
building footprint is used to look up a raster value. The centroid is
tried first; if the centroid falls outside the polygon (common for concave
or ring-shaped ``MultiPolygon`` footprints) or lands on a NoData pixel, the
guaranteed-interior ``point_on_surface`` point is used instead, matching
the fallback rule in the reference methodology.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio

from building_year.logging_utils import get_logger

logger = get_logger(__name__)


def _representative_points(footprints: gpd.GeoDataFrame) -> tuple[list, list, list]:
    """Compute centroid and point-on-surface fallback points per building.

    Args:
        footprints: Building footprints in EPSG:4326.

    Returns:
        A tuple ``(centroids, fallback_points, used_fallback_flags)`` where
        ``used_fallback_flags`` marks buildings whose centroid falls
        outside their own geometry.
    """
    centroids = []
    fallback_points = []
    used_fallback = []
    for geometry in footprints.geometry:
        centroid = geometry.centroid
        outside = not geometry.contains(centroid)
        centroids.append(centroid)
        fallback_points.append(geometry.representative_point() if outside else centroid)
        used_fallback.append(outside)
    return centroids, fallback_points, used_fallback


def sample_raster_at_buildings(
    footprints: gpd.GeoDataFrame,
    raster_path: str | Path,
    valid_min: float | None = None,
    valid_max: float | None = None,
    nodata_values: tuple[float, ...] = (0,),
) -> gpd.GeoDataFrame:
    """Sample a single-band raster at each building's representative point.

    Args:
        footprints: Building footprints in EPSG:4326, with a ``building_id``
            column.
        raster_path: Path to a local single-band raster (e.g. cropped WSF
            or GHSL raster).
        valid_min: Optional minimum accepted pixel value; values below are
            treated as invalid.
        valid_max: Optional maximum accepted pixel value; values above are
            treated as invalid.
        nodata_values: Pixel values treated as NoData / no detection.

    Returns:
        A DataFrame indexed like ``footprints`` with columns:

        - ``pixel_value``: sampled raster value, or NaN if invalid/NoData.
        - ``valid``: boolean, whether a usable value was extracted.
        - ``sampling_method``: ``"centroid"`` or ``"point_on_surface"``.
    """
    centroids, fallbacks, used_fallback = _representative_points(footprints)

    with rasterio.open(raster_path) as src:
        raster_crs = src.crs
        centroid_gs = gpd.GeoSeries(centroids, crs=footprints.crs).to_crs(raster_crs)
        fallback_gs = gpd.GeoSeries(fallbacks, crs=footprints.crs).to_crs(raster_crs)

        values = []
        methods = []
        band = src.read(1)
        transform = src.transform
        height, width = band.shape

        for centroid_pt, fallback_pt, is_fallback in zip(centroid_gs, fallback_gs, used_fallback):
            value, method = _sample_point(
                band, transform, height, width, centroid_pt, fallback_pt, is_fallback
            )
            values.append(value)
            methods.append(method)

    values = np.array(values, dtype="float64")
    valid_mask = ~np.isnan(values)
    for nodata in nodata_values:
        valid_mask &= values != nodata
    if valid_min is not None:
        valid_mask &= values >= valid_min
    if valid_max is not None:
        valid_mask &= values <= valid_max

    result = gpd.GeoDataFrame(
        {
            "pixel_value": np.where(valid_mask, values, np.nan),
            "valid": valid_mask,
            "sampling_method": methods,
        },
        index=footprints.index,
    )
    logger.info(
        "Sampled raster %s at %d buildings: %d valid values",
        Path(raster_path).name,
        len(footprints),
        int(valid_mask.sum()),
    )
    return result


def _sample_point(
    band: np.ndarray,
    transform,
    height: int,
    width: int,
    centroid_pt,
    fallback_pt,
    is_fallback: bool,
) -> tuple[float, str]:
    """Sample the raster band at the centroid, falling back if needed.

    Args:
        band: 2D raster array.
        transform: Affine transform of the raster.
        height: Raster height in pixels.
        width: Raster width in pixels.
        centroid_pt: Centroid point in the raster's CRS.
        fallback_pt: Point-on-surface fallback point in the raster's CRS.
        is_fallback: Whether the centroid is known to fall outside the
            polygon (forces trying the fallback point first).

    Returns:
        A tuple ``(value, method_used)``. ``value`` is ``nan`` if both
        points fall outside the raster extent.
    """
    points_to_try = [(fallback_pt, "point_on_surface")] if is_fallback else [(centroid_pt, "centroid")]
    points_to_try.append((fallback_pt, "point_on_surface") if not is_fallback else (centroid_pt, "centroid"))

    for point, method in points_to_try:
        col, row = ~transform * (point.x, point.y)
        row, col = int(row), int(col)
        if 0 <= row < height and 0 <= col < width:
            value = band[row, col]
            if np.isfinite(value):
                return float(value), method
    return float("nan"), "none"
