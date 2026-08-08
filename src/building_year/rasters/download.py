"""Generic helper to crop a remote Cloud Optimized GeoTIFF to an AOI.

Both remote-sensing products used for first-urbanization estimation (WSF
Evolution and GHS-BUILT-S) are published as Cloud Optimized GeoTIFFs (COGs)
that support HTTP range requests. Rather than downloading a whole global or
continental raster, this module opens the remote file through GDAL's
``/vsicurl/`` virtual file system driver and only reads/writes the pixels
that intersect the buffered convex hull of the input buildings (the "area
of interest", AOI). This keeps memory and bandwidth usage proportional to
the study area instead of the size of the global product, as required by
the "process data by windows/tiles" constraint.

A local on-disk cache (a small cropped GeoTIFF per product) is kept under
the configured cache directory so that repeated runs over the same AOI do
not re-download data.
"""

from __future__ import annotations

from pathlib import Path

import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_geom
from shapely.geometry.base import BaseGeometry
from shapely.geometry import mapping

from building_year.logging_utils import get_logger

logger = get_logger(__name__)


def download_and_crop_cog(
    url: str,
    aoi_geometry_wgs84: BaseGeometry,
    destination: str | Path,
    overwrite: bool = False,
    vsi_path: str | None = None,
) -> Path | None:
    """Crop a remote COG (or a GeoTIFF inside a remote zip) to an AOI.

    Args:
        url: HTTP(S) URL of the remote Cloud Optimized GeoTIFF. Used
            verbatim as the source when ``vsi_path`` is not given.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        destination: Local path where the cropped GeoTIFF is written.
        overwrite: If ``False`` and ``destination`` already exists, the
            cached file is reused instead of re-downloading.
        vsi_path: A fully-formed GDAL virtual-file-system path (e.g.
            ``/vsizip/vsicurl/https://.../archive.zip/inner_file.tif`` to
            read a GeoTIFF stored inside a remote zip without downloading
            the whole archive). Takes precedence over ``url`` when given.

    Returns:
        The path to the local cropped GeoTIFF, or ``None`` if the remote
        source could not be read (e.g. no network access, or the AOI does
        not intersect any valid data), in which case downstream steps
        should treat the product as unavailable rather than fail hard.
    """
    destination = Path(destination)
    if destination.exists() and not overwrite:
        logger.info("Using cached raster %s", destination)
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    source = vsi_path or (f"/vsicurl/{url}" if not url.startswith("/vsicurl/") else url)

    try:
        with rasterio.open(source) as src:
            aoi_in_src_crs = (
                aoi_geometry_wgs84
                if str(src.crs) in ("EPSG:4326", "OGC:CRS84")
                else _reproject_geometry(aoi_geometry_wgs84, "EPSG:4326", src.crs)
            )
            out_image, out_transform = mask(
                src, [mapping(aoi_in_src_crs)], crop=True, filled=True
            )
            out_meta = src.meta.copy()
            out_meta.update(
                {
                    "height": out_image.shape[1],
                    "width": out_image.shape[2],
                    "transform": out_transform,
                    "driver": "GTiff",
                }
            )
        with rasterio.open(destination, "w", **out_meta) as dst:
            dst.write(out_image)
        logger.info("Cropped %s -> %s", source, destination)
        return destination
    except Exception as exc:  # network/remote-source failures are non-fatal
        logger.warning("Could not download/crop raster from %s: %s", source, exc)
        return None


def download_and_crop_multi_tile(
    sources: list[str],
    aoi_geometry_wgs84: BaseGeometry,
    destination: str | Path,
    overwrite: bool = False,
) -> Path | None:
    """Crop and mosaic several remote raster tiles to a single AOI raster.

    Used when the AOI straddles more than one product tile (e.g. two
    adjacent WSF Evolution 2x2 degree tiles). Each source is windowed-read
    and cropped independently, then merged with :func:`rasterio.merge.merge`
    so only the AOI's footprint of each tile is ever pulled over the
    network.

    Args:
        sources: GDAL-readable source paths (plain URLs or
            ``/vsi.../`` virtual paths), one per candidate tile.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        destination: Local path where the merged, cropped GeoTIFF is written.
        overwrite: If ``False`` and ``destination`` already exists, the
            cached file is reused instead of re-downloading.

    Returns:
        The path to the local merged GeoTIFF, or ``None`` if none of the
        sources could be read.
    """
    destination = Path(destination)
    if destination.exists() and not overwrite:
        logger.info("Using cached raster %s", destination)
        return destination

    from rasterio.io import MemoryFile
    from rasterio.merge import merge

    memfiles = []
    datasets = []
    try:
        for source in sources:
            if source.startswith("/vsi"):
                vsi_source = source
            elif source.startswith("http://") or source.startswith("https://"):
                vsi_source = f"/vsicurl/{source}"
            else:
                vsi_source = source  # local file path
            try:
                with rasterio.open(vsi_source) as src:
                    aoi_in_src_crs = (
                        aoi_geometry_wgs84
                        if str(src.crs) in ("EPSG:4326", "OGC:CRS84")
                        else _reproject_geometry(aoi_geometry_wgs84, "EPSG:4326", src.crs)
                    )
                    out_image, out_transform = mask(
                        src, [mapping(aoi_in_src_crs)], crop=True, filled=True
                    )
                    out_meta = src.meta.copy()
                    out_meta.update(
                        {
                            "height": out_image.shape[1],
                            "width": out_image.shape[2],
                            "transform": out_transform,
                            "driver": "GTiff",
                        }
                    )
                memfile = MemoryFile()
                with memfile.open(**out_meta) as mem_dst:
                    mem_dst.write(out_image)
                memfiles.append(memfile)
                datasets.append(memfile.open())
            except Exception as exc:
                logger.warning("Skipping unreadable tile %s: %s", source, exc)

        if not datasets:
            return None

        merged_image, merged_transform = merge(datasets)
        out_meta = datasets[0].meta.copy()
        out_meta.update(
            {
                "height": merged_image.shape[1],
                "width": merged_image.shape[2],
                "transform": merged_transform,
            }
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(destination, "w", **out_meta) as dst:
            dst.write(merged_image)
        logger.info("Merged %d tile(s) -> %s", len(datasets), destination)
        return destination
    finally:
        for ds in datasets:
            ds.close()
        for mf in memfiles:
            mf.close()


def _reproject_geometry(geometry: BaseGeometry, src_crs: str, dst_crs) -> BaseGeometry:
    """Reproject a shapely geometry between CRS using rasterio.warp.

    Args:
        geometry: Input shapely geometry.
        src_crs: Source CRS, e.g. ``"EPSG:4326"``.
        dst_crs: Destination CRS understood by rasterio.

    Returns:
        The reprojected shapely geometry.
    """
    from shapely.geometry import shape

    reprojected = transform_geom(src_crs, dst_crs, mapping(geometry))
    return shape(reprojected)
