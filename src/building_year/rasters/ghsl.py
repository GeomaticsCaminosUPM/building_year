"""Global Human Settlement Layer - Built-up Surface (GHS-BUILT-S) access.

GHS-BUILT-S (product ``GHS_BUILT_S_GLOBE_R2023A``, JRC) reports, per 100 m
Mollweide (EPSG:54009) grid cell and per 5-year epoch (1975, 1980, ...,
2020), the built-up surface in square meters within that cell. JRC
publishes this as global mosaics but also, more practically for a
building-scale AOI, as small per-tile zip archives on a fixed 1,000 x
1,000 km Mollweide grid (tile identifiers ``R{row}_C{col}``, a handful of
MB each). This module maps the AOI's centroid to its ``(row, col)`` tile(s)
using the documented grid origin, downloads only the covering tile(s) in
full (a few MB, unlike the ~1-2 GB global mosaics), and crops/mosaics them
to the AOI.

Reclassification threshold: the reference methodology calls a 100x100 m
cell "built" when more than 1000 m^2 (10%) of its 10000 m^2 area is
built-up surface. That 10% rule, not the literal 1000 m^2 figure, is what
:data:`GHSL_BUILT_FRACTION_THRESHOLD` encodes, computed against each
raster's actual cell area via :func:`cell_area_m2`.
"""

from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path

import rasterio
import requests
from pyproj import Transformer
from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger
from building_year.rasters.download import download_and_crop_multi_tile

logger = get_logger(__name__)

#: Epochs published by GHS-BUILT-S R2023A. Epochs > 2020 are projected and
#: excluded by default (see `include_projected_epochs` in the pipeline config).
GHSL_EPOCHS = (1975, 1980, 1985, 1990, 1995, 2000, 2005, 2010, 2015, 2020)

#: JRC's per-tile zip archive URL template (Mollweide, 100 m grid).
GHSL_TILE_ZIP_URL_TEMPLATE = (
    "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/"
    "GHS_BUILT_S_E{epoch}_GLOBE_R2023A_54009_100/V1-0/tiles/"
    "GHS_BUILT_S_E{epoch}_GLOBE_R2023A_54009_100_V1_0_R{row}_C{col}.zip"
)
GHSL_TILE_INNER_TIF_TEMPLATE = "GHS_BUILT_S_E{epoch}_GLOBE_R2023A_54009_100_V1_0_R{row}_C{col}.tif"

#: GHSL Mollweide tiling grid parameters (top-left origin and tile size, meters).
_GRID_ORIGIN_X = -18_041_000.0
_GRID_ORIGIN_Y = 9_020_000.0
_GRID_TILE_SIZE_M = 1_000_000.0

#: Fraction of a cell's area that must be built-up to reclassify it as "built".
#: The reference methodology's 1000 m^2 / 10000 m^2 rule is exactly 10%.
GHSL_BUILT_FRACTION_THRESHOLD = 0.10

_WGS84_TO_MOLLWEIDE = Transformer.from_crs("EPSG:4326", "ESRI:54009", always_xy=True)


def _tiles_covering_bounds(aoi_geometry_wgs84: BaseGeometry) -> list[tuple[int, int]]:
    """List the GHSL ``(row, col)`` tile indices intersecting an AOI.

    Args:
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.

    Returns:
        A list of ``(row, col)`` tile identifiers (1-indexed, per JRC's
        naming convention).
    """
    minx, miny, maxx, maxy = aoi_geometry_wgs84.bounds
    corners_lonlat = [(minx, miny), (minx, maxy), (maxx, miny), (maxx, maxy)]
    tiles = set()
    for lon, lat in corners_lonlat:
        x, y = _WGS84_TO_MOLLWEIDE.transform(lon, lat)
        col = int((x - _GRID_ORIGIN_X) // _GRID_TILE_SIZE_M) + 1
        row = int((_GRID_ORIGIN_Y - y) // _GRID_TILE_SIZE_M) + 1
        tiles.add((row, col))
    return sorted(tiles)


def _download_and_extract_tile(epoch: int, row: int, col: int, raw_cache_dir: Path) -> Path | None:
    """Download one GHSL tile zip in full and extract its GeoTIFF.

    Args:
        epoch: GHSL epoch year.
        row: Mollweide grid row index.
        col: Mollweide grid column index.
        raw_cache_dir: Directory used to cache the extracted GeoTIFF.

    Returns:
        Path to the locally extracted GeoTIFF, or ``None`` if the tile
        does not exist on the server (e.g. an all-ocean tile) or the
        download failed.
    """
    inner_tif_name = GHSL_TILE_INNER_TIF_TEMPLATE.format(epoch=epoch, row=row, col=col)
    extracted_path = raw_cache_dir / inner_tif_name
    if extracted_path.exists():
        return extracted_path

    url = GHSL_TILE_ZIP_URL_TEMPLATE.format(epoch=epoch, row=row, col=col)
    try:
        response = requests.get(url, timeout=60)
        if response.status_code != 200:
            logger.warning("GHSL tile R%d_C%d epoch %d not available (HTTP %d)", row, col, epoch, response.status_code)
            return None
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            raw_cache_dir.mkdir(parents=True, exist_ok=True)
            with archive.open(inner_tif_name) as member, open(extracted_path, "wb") as out_file:
                out_file.write(member.read())
        return extracted_path
    except Exception as exc:
        logger.warning("Could not download/extract GHSL tile R%d_C%d epoch %d: %s", row, col, epoch, exc)
        return None


def cell_area_m2(raster_path: str | Path) -> float:
    """Compute the exact ground area, in square meters, of one pixel.

    Args:
        raster_path: Path to a local GHSL raster (projected CRS, meters).

    Returns:
        Cell area in square meters (``resolution_x * resolution_y``).
    """
    with rasterio.open(raster_path) as src:
        res_x, res_y = src.res
    return abs(res_x * res_y)


def download_ghsl_epochs(
    aoi_geometry_wgs84: BaseGeometry,
    cache_dir: str | Path,
    epochs: tuple[int, ...] = GHSL_EPOCHS,
    include_projected_epochs: bool = False,
    overwrite: bool = False,
) -> dict[int, Path]:
    """Download and crop GHS-BUILT-S rasters for the requested epochs.

    Args:
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        cache_dir: Directory where cropped rasters are cached.
        epochs: Epoch years to fetch. Defaults to all epochs 1975-2020.
        include_projected_epochs: If ``False`` (default), epochs beyond
            2020 (projected/future) are silently dropped, per the
            "do not use projected epochs by default" rule.
        overwrite: Force re-download even if cached files exist.

    Returns:
        Mapping from epoch year to the local cropped GeoTIFF path, for the
        epochs that could be successfully retrieved.
    """
    cache_dir = Path(cache_dir)
    ghsl_cache_dir = cache_dir / "ghsl"
    usable_epochs = [e for e in epochs if include_projected_epochs or e <= 2020]
    tiles = _tiles_covering_bounds(aoi_geometry_wgs84)

    results: dict[int, Path] = {}
    with tempfile.TemporaryDirectory(prefix="ghsl_raw_tiles_") as raw_tmp_dir:
        raw_tmp_path = Path(raw_tmp_dir)
        for epoch in usable_epochs:
            destination = ghsl_cache_dir / f"ghsl_built_s_{epoch}_aoi.tif"
            if destination.exists() and not overwrite:
                logger.info("Using cached raster %s", destination)
                results[epoch] = destination
                continue

            logger.info("Fetching GHS-BUILT-S epoch %d cropped to AOI (tiles %s)", epoch, tiles)
            local_tiles = [
                str(path)
                for row, col in tiles
                if (path := _download_and_extract_tile(epoch, row, col, raw_tmp_path)) is not None
            ]
            if not local_tiles:
                logger.warning("No GHSL tiles available for epoch %d", epoch)
                continue
            path = download_and_crop_multi_tile(local_tiles, aoi_geometry_wgs84, destination, overwrite=overwrite)
            if path is not None:
                results[epoch] = path
            # Raw full-tile extracts are only needed to produce the cropped
            # file above; remove them immediately to avoid accumulating
            # multi-MB per-epoch tiles that duplicate the small cropped output.
            for local_tile in local_tiles:
                Path(local_tile).unlink(missing_ok=True)
    return results
