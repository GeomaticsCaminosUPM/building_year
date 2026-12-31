"""WSF Evolution and GHS-BUILT-S rasters of the area of interest.

``pycensus.land.urbanization`` downloads the layers for the bounds of the area. Here they are masked with the
area polygon and saved in the cache folder of a run, as ``wsf/wsf_evolution_aoi.tif`` and
``ghsl/ghsl_built_s_<epoch>_aoi.tif``. A file that exists is reused.

WSF Evolution holds the first year (1985 to 2015) in which a 30 m pixel is settlement. GHS-BUILT-S holds the
built surface in m2 of each 100 m cell, one raster per epoch of five years. Neither is a cadastral date.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import rasterio
from pycensus.land.urbanization import ghsl_built, wsf_evolution
from rasterio.mask import mask
from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

WSF_VALID_START_YEAR, WSF_VALID_END_YEAR = wsf_evolution.YEARS
WSF_NODATA_VALUE = wsf_evolution.NODATA
#: Epochs used. Later ones are projections.
GHSL_EPOCHS = tuple(e for e in ghsl_built.EPOCHS if e <= 2020)
#: Share of a cell that must be built surface to call the cell built (1000 m2 of a 100 m cell).
GHSL_BUILT_FRACTION_THRESHOLD = 0.10


def cell_area_m2(raster_path: str | Path) -> float:
    """Area of one pixel of a raster in a metric CRS.

    Args:
        raster_path: Raster file.

    Returns:
        Square metres.
    """
    with rasterio.open(raster_path) as src:
        res_x, res_y = src.res
    return abs(res_x * res_y)


def download_wsf_evolution(area: BaseGeometry, cache_dir: str | Path, overwrite: bool = False) -> Path | None:
    """WSF Evolution of the area.

    Args:
        area: Area of interest in EPSG:4326.
        cache_dir: Cache folder of the run.
        overwrite: Download again.

    Returns:
        The GeoTIFF, or ``None`` when the product cannot be read.
    """
    destination = Path(cache_dir) / "wsf" / "wsf_evolution_aoi.tif"
    if destination.exists() and not overwrite:
        return destination
    try:
        source = wsf_evolution.download(area, cache_dir, refresh=overwrite)
        return _mask_to_area(source, area, destination)
    except Exception as exc:  # noqa: BLE001  (a missing product does not stop a run)
        logger.warning("WSF Evolution not available: %s", exc)
        return None


def download_ghsl_epochs(area: BaseGeometry, cache_dir: str | Path, overwrite: bool = False) -> dict[int, Path]:
    """GHS-BUILT-S of the area for every epoch of :data:`GHSL_EPOCHS`.

    Args:
        area: Area of interest in EPSG:4326.
        cache_dir: Cache folder of the run.
        overwrite: Download again.

    Returns:
        ``{epoch: GeoTIFF}`` of the epochs that could be read.
    """
    found: dict[int, Path] = {}
    for epoch in GHSL_EPOCHS:
        destination = Path(cache_dir) / "ghsl" / f"ghsl_built_s_{epoch}_aoi.tif"
        if not destination.exists() or overwrite:
            try:
                source = ghsl_built.download(area, cache_dir, epoch=epoch, refresh=overwrite)
                _mask_to_area(source, area, destination)
            except Exception as exc:  # noqa: BLE001  (a missing epoch does not stop a run)
                logger.warning("GHSL epoch %d not available: %s", epoch, exc)
                continue
        found[epoch] = destination
    return found


def _mask_to_area(source: Path, area: BaseGeometry, destination: Path) -> Path:
    """Copy of a raster cropped to a polygon, NoData outside it."""
    with rasterio.open(source) as src:
        polygon = gpd.GeoSeries([area], crs=4326).to_crs(src.crs).iloc[0]
        data, transform = mask(src, [polygon], crop=True, filled=True)
        profile = src.profile
    profile.update(height=data.shape[1], width=data.shape[2], transform=transform)
    for key in ("blockxsize", "blockysize", "tiled"):
        profile.pop(key, None)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(destination, "w", **profile) as dst:
        dst.write(data)
    return destination
