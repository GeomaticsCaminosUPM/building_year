"""World Settlement Footprint Evolution (WSF Evolution) access.

WSF Evolution, produced by DLR (German Aerospace Center), is a global
30 m raster where each pixel holds the estimated year (1985-2015) in which
built-up land cover was first detected at that location, or 0 where no
settlement was ever detected / no data is available. DLR's geoservice
publishes it as a set of individually downloadable Cloud Optimized
GeoTIFF tiles on a fixed 2x2 degree lon/lat grid, named by the tile's
south-west corner, e.g. tile ``WSFevolution_v1_-86_8`` covers
longitude [-86, -84) and latitude [8, 10). The south-west corner of the
tile containing a coordinate is obtained by flooring the coordinate to
the nearest lower multiple of 2::

    tile_origin = floor(coordinate / 2) * 2

This module downloads only the tiles intersecting the AOI bounding box
(usually one, occasionally two or four near a tile boundary) using
windowed HTTP range reads, and mosaics them into a single cropped raster.

Interpretation, per the reference methodology: this value is **not** a
cadastral construction date. It is the first year in which the 30 m cell
containing a building appears as built-up surface. Several buildings can
therefore legitimately share the same WSF year if they fall in the same
pixel, and small buildings can be affected by surrounding streets, yards or
adjacent structures ("mixed pixel" effect).
"""

from __future__ import annotations

import math
from pathlib import Path

from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger
from building_year.rasters.download import download_and_crop_multi_tile

logger = get_logger(__name__)

#: Base directory of the DLR WSF Evolution tile archive.
WSF_EVOLUTION_BASE_URL = "https://download.geoservice.dlr.de/WSF_EVO/files"

#: Size, in degrees, of one WSF Evolution tile.
WSF_TILE_SIZE_DEG = 2

#: Valid year range documented for the product; 0 means "no settlement / no data".
WSF_VALID_START_YEAR = 1985
WSF_VALID_END_YEAR = 2015
WSF_NODATA_VALUE = 0


def _tile_origin(coordinate: float) -> int:
    """Floor a coordinate to the south-west corner of its WSF tile.

    Args:
        coordinate: A longitude or latitude value in degrees.

    Returns:
        The tile origin, a multiple of :data:`WSF_TILE_SIZE_DEG`.
    """
    return int(math.floor(coordinate / WSF_TILE_SIZE_DEG) * WSF_TILE_SIZE_DEG)


def _tiles_covering_bounds(minx: float, miny: float, maxx: float, maxy: float) -> list[tuple[int, int]]:
    """List the WSF tile origins (lon, lat) intersecting a bounding box.

    Args:
        minx: Western bound (degrees).
        miny: Southern bound (degrees).
        maxx: Eastern bound (degrees).
        maxy: Northern bound (degrees).

    Returns:
        A list of ``(lon_origin, lat_origin)`` tile identifiers.
    """
    lon_start = _tile_origin(minx)
    lat_start = _tile_origin(miny)
    lons = range(lon_start, _tile_origin(maxx) + WSF_TILE_SIZE_DEG, WSF_TILE_SIZE_DEG)
    lats = range(lat_start, _tile_origin(maxy) + WSF_TILE_SIZE_DEG, WSF_TILE_SIZE_DEG)
    return [(lon, lat) for lon in lons for lat in lats]


def _tile_url(lon: int, lat: int) -> str:
    """Build the download URL for a single WSF Evolution tile.

    Args:
        lon: Tile south-west longitude origin.
        lat: Tile south-west latitude origin.

    Returns:
        The full HTTPS URL of the tile's GeoTIFF.
    """
    name = f"WSFevolution_v1_{lon}_{lat}"
    return f"{WSF_EVOLUTION_BASE_URL}/{name}/{name}.tif"


def download_wsf_evolution(
    aoi_geometry_wgs84: BaseGeometry,
    cache_dir: str | Path,
    overwrite: bool = False,
) -> Path | None:
    """Download and crop the WSF Evolution raster to the area of interest.

    Args:
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        cache_dir: Directory where the cropped raster is cached.
        overwrite: Force re-download even if a cached file exists.

    Returns:
        Path to the local cropped (and, if needed, mosaicked) GeoTIFF, or
        ``None`` if none of the covering tiles could be read.
    """
    cache_dir = Path(cache_dir)
    destination = cache_dir / "wsf" / "wsf_evolution_aoi.tif"

    minx, miny, maxx, maxy = aoi_geometry_wgs84.bounds
    tiles = _tiles_covering_bounds(minx, miny, maxx, maxy)
    urls = [_tile_url(lon, lat) for lon, lat in tiles]
    logger.info("Fetching WSF Evolution cropped to AOI from %d tile(s): %s", len(tiles), tiles)
    return download_and_crop_multi_tile(urls, aoi_geometry_wgs84, destination, overwrite=overwrite)
