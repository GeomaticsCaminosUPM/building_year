"""CRS handling helpers.

Remote-sensing raster sampling, buffering and area computations must never
be performed directly in geographic degrees (EPSG:4326), since a degree of
longitude does not represent a constant metric distance. This module
implements the rule used throughout the package: inputs and outputs stay in
EPSG:4326, but every metric operation (buffers, centroids used for
rasterization, zonal statistics) is carried out in an automatically chosen
UTM projection whose zone is derived from the centroid of the area of
interest.

The UTM zone number is computed with the standard formula::

    zone = floor((longitude + 180) / 6) + 1

and the hemisphere (EPSG 326xx for north, 327xx for south) is chosen from
the sign of the latitude of the centroid.
"""

from __future__ import annotations

import math

from shapely.geometry.base import BaseGeometry


def estimate_utm_epsg(geometry: BaseGeometry) -> int:
    """Estimate a suitable UTM EPSG code for a geometry in EPSG:4326.

    The zone is derived from the centroid of the geometry. This is a
    pragmatic approximation: if the geometry spans multiple UTM zones the
    single zone containing the centroid is still used, which is adequate
    for the buffer/area/rasterization operations performed in this
    package (typically city-sized areas of interest).

    Args:
        geometry: A shapely geometry expressed in EPSG:4326 (lon/lat).

    Returns:
        The EPSG code of the estimated UTM projection, e.g. ``32611`` for
        UTM zone 11N.
    """
    centroid = geometry.centroid
    lon, lat = centroid.x, centroid.y
    zone = int(math.floor((lon + 180.0) / 6.0) + 1)
    zone = min(max(zone, 1), 60)
    base = 32600 if lat >= 0 else 32700
    return base + zone
