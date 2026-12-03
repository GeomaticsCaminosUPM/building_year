"""One raster with the latest construction or modification year, covering the whole AOI.

Per pixel of the working grid (the WSF Evolution grid, 30 m)::

    first = WSF Evolution year; where it is empty, the first GHSL epoch with built-up area
    last  = latest year in which the change detection flagged the pixel (optional)
    value = max(first, last)        # the latest of construction and modification

The raster covers the buffered hull of the footprints (the AOI used to crop every product), not only
the footprints. The change layer is per pixel evidence, noisier than the per-building result, and is
only applied to pixels that are already built (``first`` is known).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject

from building_year.logging_utils import get_logger
from building_year.rasters.ghsl import GHSL_BUILT_FRACTION_THRESHOLD, cell_area_m2, download_ghsl_epochs
from building_year.rasters.wsf_evolution import (
    WSF_NODATA_VALUE,
    WSF_VALID_END_YEAR,
    WSF_VALID_START_YEAR,
    download_wsf_evolution,
)

logger = get_logger(__name__)

NODATA = 0  # uint16 raster, 0 = no built-up area / unknown
LAST_CHANGE_NAME = "changes/last_change_year.tif"


def write_last_change_raster(flags_by_year: dict[int, tuple[np.ndarray, "xr.DataArray"]] | dict, path, crs_epsg: int) -> Path | None:
    """Write the latest flagged year per pixel (0 where never flagged) as a GeoTIFF.

    Args:
        flags_by_year: ``{year: (boolean_array, template)}``; ``template`` is an xarray
            object with 1-D ``x`` and ``y`` coordinates of the common grid.
        path: Output GeoTIFF path.
        crs_epsg: EPSG code of the grid (the AOI's UTM zone).

    Returns:
        The path, or ``None`` when there is nothing to write.
    """
    if not flags_by_year:
        return None
    years = sorted(flags_by_year)
    template = flags_by_year[years[0]][1]
    x, y = np.asarray(template["x"].values, float), np.asarray(template["y"].values, float)
    dx, dy = abs(x[1] - x[0]), abs(y[1] - y[0])
    last = np.zeros((len(y), len(x)), dtype="uint16")
    for year in years:  # ascending: later years overwrite
        last[np.asarray(flags_by_year[year][0], bool)] = year
    if y[0] < y[-1]:  # north-up
        last = last[::-1]
    transform = from_origin(x.min() - dx / 2, max(y.max(), y.min()) + dy / 2, dx, dy)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=last.shape[0], width=last.shape[1], count=1,
                       dtype="uint16", crs=f"EPSG:{crs_epsg}", transform=transform, nodata=NODATA,
                       compress="deflate") as dst:
        dst.write(last, 1)
    return path


def _onto(src_path, dst_shape, dst_transform, dst_crs, resampling=Resampling.nearest) -> np.ndarray:
    """Read ``src_path`` resampled onto the destination grid."""
    out = np.zeros(dst_shape, dtype="float32")
    with rasterio.open(src_path) as src:
        reproject(rasterio.band(src, 1), out, src_transform=src.transform, src_crs=src.crs,
                  dst_transform=dst_transform, dst_crs=dst_crs, resampling=resampling,
                  src_nodata=src.nodata, dst_nodata=0)
    return out


def combine_years(first: np.ndarray, last: np.ndarray | None = None) -> np.ndarray:
    """``max(first, last)`` per pixel; ``last`` only counts where ``first`` is known (> 0).

    Args:
        first: First construction year per pixel (0 = unknown).
        last: Latest flagged change year per pixel (0 = none), same shape, or ``None``.

    Returns:
        uint16 array, 0 where ``first`` is unknown.
    """
    first = np.asarray(first, dtype="float32")
    out = np.where(first > 0, first, 0)
    if last is not None:
        last = np.asarray(last, dtype="float32")
        out = np.where((first > 0) & (last > first), last, out)
    return out.astype("uint16")


def year_raster(cache_dir, out_path=None, *, aoi=None, last_change_raster=None, overwrite: bool = False) -> Path:
    """Write the raster of the latest of first construction and last modification year over the AOI.

    Args:
        cache_dir: Cache directory of a run (``<output_dir>/cache``): ``wsf/``, ``ghsl/`` and
            ``changes/last_change_year.tif`` (written by :func:`building_year.pipeline_changes.detect_changes`
            when it is given ``change_raster_path``).
        out_path: Output GeoTIFF; default ``<cache_dir>/year/year_raster.tif``.
        aoi: Optional AOI polygon (EPSG:4326). When given, the WSF and GHSL rasters are fetched
            (or reused from the cache) for this AOI, so the raster covers all of it.
        last_change_raster: Path of the per-pixel change raster; default is the cached one when it exists.
        overwrite: Re-download inputs and rewrite the output.

    Returns:
        Path of the GeoTIFF (uint16 years, 0 = no built-up area), on the WSF 30 m grid.

    Raises:
        FileNotFoundError: If neither a WSF nor a GHSL raster is available.
    """
    cache_dir = Path(cache_dir)
    out_path = Path(out_path) if out_path else cache_dir / "year" / "year_raster.tif"
    if out_path.exists() and not overwrite:
        return out_path
    wsf = cache_dir / "wsf" / "wsf_evolution_aoi.tif"
    if aoi is not None:
        wsf = download_wsf_evolution(aoi, cache_dir, overwrite=overwrite) or wsf
        ghsl = download_ghsl_epochs(aoi, cache_dir, overwrite=overwrite)
    else:
        ghsl = {int(p.stem.split("_")[3]): p for p in sorted((cache_dir / "ghsl").glob("ghsl_built_s_*_aoi.tif"))}
    wsf = Path(wsf) if wsf and Path(wsf).exists() else None
    if wsf is None and not ghsl:
        raise FileNotFoundError(f"No WSF or GHSL raster in {cache_dir}; pass `aoi` to download them")

    base = wsf if wsf is not None else ghsl[min(ghsl)]
    with rasterio.open(base) as src:
        shape, transform, crs, profile = (src.height, src.width), src.transform, src.crs, src.profile
    first = np.zeros(shape, dtype="float32")
    if wsf is not None:
        w = _onto(wsf, shape, transform, crs)
        first = np.where((w >= WSF_VALID_START_YEAR) & (w <= WSF_VALID_END_YEAR) & (w != WSF_NODATA_VALUE), w, 0)
    for epoch in sorted(ghsl):  # fill what WSF leaves empty with the first built-up GHSL epoch
        g = _onto(ghsl[epoch], shape, transform, crs, Resampling.average)
        # averaged cell area on the base grid -> compare with the same built fraction of a base cell
        built = g > cell_area_m2(ghsl[epoch]) * GHSL_BUILT_FRACTION_THRESHOLD
        first = np.where((first == 0) & built, epoch, first)

    last = None
    change = Path(last_change_raster) if last_change_raster else cache_dir / LAST_CHANGE_NAME
    if change.exists():
        last = _onto(change, shape, transform, crs)
    out = combine_years(first, last)
    profile.update(driver="GTiff", dtype="uint16", count=1, nodata=NODATA, compress="deflate")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(out, 1)
    logger.info("Year raster written to %s (%d built pixels)", out_path, int((out > 0).sum()))
    return out_path
