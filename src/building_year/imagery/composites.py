"""Cloud-masked annual median composites from Landsat and Sentinel-2 scenes.

For each calendar year, every valid (cloud/shadow/snow/saturation-free)
observation within the configured seasonal window is loaded onto a common
grid and reduced with a per-pixel median, matching the reference
methodology's requirement to build one annual composite per sensor family
rather than comparing single scenes. Landsat pixels are masked using the
``QA_PIXEL`` bit-packed quality band (bits 1-4: dilated cloud, cirrus,
cloud, cloud shadow; bit 5: snow). Sentinel-2 pixels are masked using the
Scene Classification (``SCL``) band, excluding classes 3 (cloud shadow), 8
(cloud medium probability), 9 (cloud high probability), 10 (thin cirrus)
and 11 (snow/ice). NoData is never substituted with zero, since a zero
surface-reflectance value is indistinguishable from a real dark pixel.
"""

from __future__ import annotations

import numpy as np
import odc.stac
import pystac
import xarray as xr
from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

#: Landsat QA_PIXEL bits marking dilated cloud, cirrus, cloud, cloud shadow, snow.
_LANDSAT_QA_BAD_BITS = (1, 2, 3, 4, 5)
#: Sentinel-2 SCL classes considered invalid for compositing.
_SENTINEL2_SCL_BAD_CLASSES = (0, 1, 3, 8, 9, 10, 11)


def _mask_landsat(dataset: xr.Dataset) -> xr.Dataset:
    """Apply the Landsat QA_PIXEL cloud/shadow/snow mask.

    Args:
        dataset: Dataset with a ``qa_pixel`` variable and reflectance bands.

    Returns:
        The dataset with invalid pixels set to NaN in reflectance bands.
    """
    qa = dataset["qa_pixel"].astype("uint16")
    bad = xr.zeros_like(qa, dtype=bool)
    for bit in _LANDSAT_QA_BAD_BITS:
        bad = bad | ((qa & (1 << bit)) != 0)
    reflectance_bands = [b for b in dataset.data_vars if b != "qa_pixel"]
    for band in reflectance_bands:
        dataset[band] = dataset[band].where(~bad)
    return dataset


def _mask_sentinel2(dataset: xr.Dataset) -> xr.Dataset:
    """Apply the Sentinel-2 Scene Classification (SCL) mask.

    Args:
        dataset: Dataset with an ``scl`` variable and reflectance bands.

    Returns:
        The dataset with invalid pixels set to NaN in reflectance bands.
    """
    scl = dataset["scl"]
    bad = scl.isin(_SENTINEL2_SCL_BAD_CLASSES)
    reflectance_bands = [b for b in dataset.data_vars if b != "scl"]
    for band in reflectance_bands:
        dataset[band] = dataset[band].where(~bad)
    return dataset


def build_annual_composites(
    items: list[pystac.Item],
    band_map: dict[str, str],
    aoi_geometry_wgs84: BaseGeometry,
    resolution_m: float,
    crs_epsg: int,
    sensor_family: str,
    reflectance_scale: float = 0.0000275,
    reflectance_offset: float = -0.2,
    minimum_clear_observations: int = 2,
) -> dict[int, xr.Dataset]:
    """Build one cloud-masked median composite per calendar year.

    Args:
        items: STAC items (already filtered for required bands), typically
            from :func:`building_year.imagery.landsat.search_landsat_items`
            or :func:`building_year.imagery.sentinel2.search_sentinel2_items`.
        band_map: Mapping of common band names to native asset keys, plus
            a ``"qa_pixel"`` (Landsat) or ``"scl"``/``"SCL"`` (Sentinel-2)
            mask band.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326 used to
            clip the loaded arrays.
        resolution_m: Target pixel size in meters of the output grid.
        crs_epsg: EPSG code of the projected CRS used for the output grid
            (typically the AOI's UTM zone).
        sensor_family: Either ``"landsat"`` or ``"sentinel2"``, selects the
            cloud-masking rule to apply.
        reflectance_scale: Multiplicative factor converting digital numbers
            to surface reflectance (Collection 2 Level-2 default for
            Landsat; Sentinel-2 assets are already scaled reflectance so
            this is only used for Landsat).
        reflectance_offset: Additive offset converting digital numbers to
            surface reflectance (Landsat Collection 2 Level-2 default).
        minimum_clear_observations: Minimum number of valid observations
            required for a year to be considered covered; years below this
            threshold are dropped and logged as insufficient coverage.

    Returns:
        Mapping from year to an ``xarray.Dataset`` annual median composite
        with one variable per common band name, in surface reflectance
        units, on the requested grid and CRS.
    """
    if not items:
        return {}

    common_names = [name for name in band_map if band_map[name] not in ("qa_pixel", "SCL", "scl")]
    mask_common_name = "qa_pixel" if sensor_family == "landsat" else "scl"
    load_bands = list(band_map.values())

    loaded = odc.stac.load(
        items,
        bands=load_bands,
        crs=f"EPSG:{crs_epsg}",
        resolution=resolution_m,
        geopolygon=aoi_geometry_wgs84.__geo_interface__,
        chunks={"x": 512, "y": 512},
        # Individual STAC assets on Planetary Computer are occasionally
        # unreadable (e.g. LE07_L2SP_020050_20220308_..._SR_B2.TIF serves an
        # HTML "Invalid download identifier" body instead of a GeoTIFF). The
        # default aborts the entire multi-decade load on the first such asset,
        # which would make the whole pipeline unusable for one bad scene; with
        # fail_on_error=False the bad scene's pixels come back as nodata and
        # the annual median simply ignores them (each year is built from many
        # scenes, and years below `minimum_clear_observations` are dropped).
        fail_on_error=False,
    )
    rename_map = {native: common for common, native in band_map.items()}
    loaded = loaded.rename({k: v for k, v in rename_map.items() if k in loaded.data_vars})

    if sensor_family == "landsat":
        loaded = _mask_landsat(loaded)
        for name in common_names:
            loaded[name] = loaded[name].astype("float32") * reflectance_scale + reflectance_offset
    else:
        loaded = _mask_sentinel2(loaded)
        for name in common_names:
            loaded[name] = loaded[name].astype("float32") / 10000.0

    composites: dict[int, xr.Dataset] = {}
    years = np.unique(loaded["time"].dt.year.values)
    for year in years:
        year_slice = loaded.sel(time=loaded["time"].dt.year == year)
        clear_counts = year_slice[common_names[0]].count(dim="time").compute()
        median = year_slice[common_names].median(dim="time", skipna=True)
        median = median.where(clear_counts >= minimum_clear_observations)
        # Materialize now: composites are read repeatedly downstream (indices,
        # differencing, scoring, aggregation); without this, every one of
        # those reads would silently re-run the whole dask graph from
        # scratch, including re-fetching every scene over the network.
        median = median.compute()
        n_valid_pixels = int((clear_counts >= minimum_clear_observations).sum())
        if n_valid_pixels == 0:
            logger.warning(
                "Year %d (%s): insufficient clear observations, skipping composite",
                year,
                sensor_family,
            )
            continue
        median.attrs["n_scenes"] = int(year_slice.sizes.get("time", 0))
        composites[int(year)] = median
        logger.info("Built %s annual composite for %d from %d scenes", sensor_family, year, year_slice.sizes.get("time", 0))

    return composites
