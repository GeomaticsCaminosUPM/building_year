"""Loading and validation of user-supplied building footprint layers.

This module ingests footprints from a user file/GeoDataFrame or, if none is
given, downloads them for an AOI. It reads a vector file
(GeoPackage, GeoJSON, Shapefile, or any OGR/GeoParquet format supported by
``geopandas``/``pyogrio``), keeps only polygonal geometries, repairs invalid
geometries with a zero-width buffer (the classic ``buffer(0)`` fix, which is
equivalent to ``make_valid`` for the vast majority of self-intersecting
polygons), drops empty geometries, and guarantees a stable unique identifier
column (``building_id``) that downstream modules rely on.

The original attributes and the original file are never modified; the
function returns a new in-memory :class:`geopandas.GeoDataFrame`.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
from shapely.geometry.base import BaseGeometry

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

_POLYGONAL_TYPES = {"Polygon", "MultiPolygon"}


def _repair_geometry(geometry: BaseGeometry) -> BaseGeometry:
    """Repair an invalid geometry using the zero-buffer trick.

    Args:
        geometry: A shapely geometry, potentially self-intersecting or
            otherwise invalid.

    Returns:
        A valid shapely geometry. If the geometry was already valid it is
        returned unchanged.
    """
    if geometry is None or geometry.is_empty:
        return geometry
    if geometry.is_valid:
        return geometry
    return geometry.buffer(0)


def load_building_footprints(
    path: str | Path | gpd.GeoDataFrame | None,
    id_field: str | None = None,
    aoi=None,
    sources: str | list[str] | None = None,
    cache_dir: str | Path | None = None,
) -> gpd.GeoDataFrame:
    """Load, validate and repair a building footprint vector layer.

    Args:
        path: Vector file (GeoPackage, GeoJSON, Shapefile, GeoParquet) or a
            GeoDataFrame of footprints. ``None`` downloads footprints for
            ``aoi`` with :func:`pygeofeatures.buildings.load_footprints`.
        id_field: Name of an existing column to reuse as the stable
            ``building_id``. If ``None`` or not unique, a new sequential
            identifier is generated.
        aoi: Area of interest for the automatic download (see above).
        sources: Keys of ``pygeofeatures.buildings.SOURCES``, best first, for the automatic download.
        cache_dir: Cache directory for the automatic download.

    Returns:
        A :class:`geopandas.GeoDataFrame` with only valid ``Polygon``/
        ``MultiPolygon`` geometries, reprojected to EPSG:4326, and a unique
        ``building_id`` column.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ValueError: If the file contains no polygonal geometries after
            filtering.
    """
    if path is None:
        if aoi is None:
            raise ValueError("Provide footprints or an aoi to download them for.")
        from pygeofeatures.buildings import load_footprints
        from pygeofeatures.osm.areas import as_area

        logger.info("Downloading building footprints for the AOI")
        gdf = load_footprints(
            as_area(gpd.read_file(aoi) if isinstance(aoi, (str, Path)) else aoi),
            sources=[sources] if isinstance(sources, str) else sources,
            cache_dir=cache_dir,
        )[["geometry", "source"]]
        if gdf.empty:
            raise ValueError("No footprints found in the AOI.")
    elif isinstance(path, gpd.GeoDataFrame):
        gdf = path.copy()
    else:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Footprint file not found: {path}")
        logger.info("Loading building footprints from %s", path)
        gdf = gpd.read_file(path)

    if gdf.crs is None:
        logger.warning("Input layer has no CRS defined; assuming EPSG:4326")
        gdf = gdf.set_crs("EPSG:4326")
    else:
        gdf = gdf.to_crs("EPSG:4326")

    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["geometry"] = gdf.geometry.apply(_repair_geometry)
    gdf = gdf[~gdf.geometry.is_empty]
    gdf = gdf[gdf.geom_type.isin(_POLYGONAL_TYPES)].copy()

    if gdf.empty:
        raise ValueError(f"No valid Polygon/MultiPolygon geometries found in {path}")

    if id_field and id_field in gdf.columns and gdf[id_field].is_unique:
        gdf["building_id"] = gdf[id_field].astype(str)
        logger.info("Using existing field '%s' as building_id", id_field)
    else:
        gdf["building_id"] = [f"bld_{i:07d}" for i in range(len(gdf))]
        logger.info("Generated sequential building_id for %d buildings", len(gdf))

    gdf = gdf.reset_index(drop=True)
    logger.info(
        "Loaded %d building footprints, CRS=%s, bounds=%s",
        len(gdf),
        gdf.crs,
        tuple(gdf.total_bounds),
    )
    return gdf
