"""Area-of-interest (AOI) computation from building footprints.

The area of interest used to crop every downloaded remote-sensing product
is defined, per the project requirements, as the convex hull of all input
building footprints plus a metric buffer. Because buffering in degrees
would distort distances non-uniformly with latitude, the buffer is applied
in an automatically estimated UTM projection (see :mod:`building_year.crs`)
and the result is reprojected back to EPSG:4326 for use with STAC/WMS
services that expect geographic coordinates.
"""

from __future__ import annotations

import geopandas as gpd
from shapely.geometry.base import BaseGeometry

from building_year.crs import estimate_utm_epsg
from building_year.logging_utils import get_logger

logger = get_logger(__name__)


def compute_area_of_interest(
    footprints: gpd.GeoDataFrame,
    buffer_m: float = 300.0,
) -> BaseGeometry:
    """Compute the convex hull of all footprints, buffered by a fixed distance.

    Args:
        footprints: Building footprints in EPSG:4326.
        buffer_m: Buffer distance in meters applied around the convex hull.

    Returns:
        A shapely polygon representing the area of interest, in EPSG:4326.
    """
    union_geom = footprints.union_all() if hasattr(footprints, "union_all") else footprints.unary_union
    hull_wgs84 = union_geom.convex_hull

    utm_epsg = estimate_utm_epsg(hull_wgs84)
    hull_gdf = gpd.GeoDataFrame(geometry=[hull_wgs84], crs="EPSG:4326").to_crs(epsg=utm_epsg)
    buffered_utm = hull_gdf.geometry.iloc[0].buffer(buffer_m)

    buffered_gdf = gpd.GeoDataFrame(geometry=[buffered_utm], crs=f"EPSG:{utm_epsg}").to_crs("EPSG:4326")
    aoi = buffered_gdf.geometry.iloc[0]

    logger.info(
        "Computed AOI: convex hull of %d buildings buffered by %.1f m (UTM EPSG:%d), bounds=%s",
        len(footprints),
        buffer_m,
        utm_epsg,
        aoi.bounds,
    )
    return aoi
