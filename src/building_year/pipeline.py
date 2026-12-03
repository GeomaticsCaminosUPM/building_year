"""Top-level pipeline: from a footprint file to results, GeoPackage and map.

This is the single public entry point most users need. It wires together,
in order:

1. Loading and validating the user-supplied footprint file
   (:mod:`building_year.footprints`).
2. Computing the area of interest as the buffered convex hull of the
   footprints (:mod:`building_year.footprints.aoi`).
3. First-urbanization estimation from WSF Evolution and GHSL, if requested
   (:mod:`building_year.pipeline_urbanization`).
4. Change detection from an annual Landsat/Sentinel-2 time series, if
   requested (:mod:`building_year.pipeline_changes`).
5. Writing the results GeoPackage and CSV to the output directory.
6. Building and saving the interactive folium map
   (:mod:`building_year.maps`).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd

from building_year.config import PipelineConfig
from building_year.footprints.aoi import compute_area_of_interest
from building_year.footprints.loader import load_building_footprints
from building_year.logging_utils import get_logger
from building_year.maps.builder import build_map
from building_year.maps.export import save_map
from building_year.pipeline_changes import detect_changes
from building_year.rasters.year_raster import LAST_CHANGE_NAME, year_raster
from building_year.pipeline_urbanization import estimate_first_urbanization

logger = get_logger(__name__)

RESULTS_GEOPACKAGE_NAME = "buildings_first_construction_changes.gpkg"
RESULTS_CSV_NAME = "buildings_results.csv"
MAP_HTML_NAME = "interactive_map.html"
YEAR_RASTER_NAME = "year_raster.tif"


def run_pipeline(
    footprints_path: str | Path | gpd.GeoDataFrame | None,
    output_dir: str | Path,
    config: PipelineConfig | None = None,
    id_field: str | None = None,
    aoi=None,
    sources: str | list[str] | None = None,
) -> gpd.GeoDataFrame:
    """Run the full building-year assignment pipeline.

    Args:
        footprints_path: Vector file path or GeoDataFrame of building
            footprints. ``None`` downloads them for ``aoi`` with
            ``footprint_downloaders``.
        output_dir: Directory where all outputs (GeoPackage, CSV, cache,
            interactive map) are written. Created if it does not exist.
        config: Pipeline options; defaults to :class:`PipelineConfig`
            defaults (``assign="both"``) if not provided.
        id_field: Optional existing column to reuse as the stable
            ``building_id``.
        aoi: Area of interest (bbox ``(minx, miny, maxx, maxy)`` in
            EPSG:4326, shapely polygon, GeoDataFrame or file path). Required
            when ``footprints_path`` is ``None``.
        sources: Footprint source(s) used for the automatic download
            (default: all, best first).

    Returns:
        The results :class:`geopandas.GeoDataFrame`, with the same rows and
        geometries as the input file plus all computed columns.
    """
    config = config or PipelineConfig()
    output_dir = Path(output_dir)
    cache_dir = output_dir / "cache"
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    footprints = load_building_footprints(footprints_path, id_field=id_field, aoi=aoi, sources=sources, cache_dir=cache_dir)
    aoi = compute_area_of_interest(footprints, buffer_m=config.buffer_m)

    results = footprints
    if config.assign in ("first_urbanization", "both"):
        results = estimate_first_urbanization(results, aoi, cache_dir, overwrite=config.overwrite)
    if config.assign in ("changes", "both"):
        results = detect_changes(
            results,
            aoi,
            cache_dir,
            start_year=config.start_year,
            end_year=config.end_year,
            landsat_resolution_m=config.landsat_resolution_m,
            max_cloud_cover_landsat=config.max_cloud_cover_landsat,
            max_cloud_cover_sentinel2=config.max_cloud_cover_sentinel2,
            minimum_changed_pixel_fraction=config.minimum_changed_pixel_fraction,
            minimum_persistent_years=config.minimum_persistent_years,
            change_raster_path=cache_dir / LAST_CHANGE_NAME,
        )

    _write_outputs(results, output_dir)
    try:  # raster of the latest construction/modification year over the whole AOI
        year_raster(cache_dir, output_dir / YEAR_RASTER_NAME, aoi=aoi)
    except Exception as exc:  # noqa: BLE001  (a missing product must not fail the run)
        logger.warning("Year raster not written: %s", exc)

    map_mode = "both" if config.assign == "both" else config.assign
    fmap = build_map(results, mode=map_mode)
    save_map(fmap, output_dir / MAP_HTML_NAME)

    logger.info("Pipeline complete. Outputs written to %s", output_dir)
    return results


def _write_outputs(results: gpd.GeoDataFrame, output_dir: Path) -> None:
    """Write the results GeoPackage and CSV to the output directory.

    Args:
        results: Final results GeoDataFrame.
        output_dir: Destination directory.
    """
    gpkg_path = output_dir / RESULTS_GEOPACKAGE_NAME
    csv_path = output_dir / RESULTS_CSV_NAME

    to_write = results.copy()
    for column in to_write.columns:
        if to_write[column].apply(lambda v: isinstance(v, (list, tuple))).any():
            to_write[column] = to_write[column].apply(
                lambda v: ",".join(str(x) for x in v) if isinstance(v, (list, tuple)) else v
            )

    to_write.to_file(gpkg_path, driver="GPKG")
    to_write.drop(columns="geometry").to_csv(csv_path, index=False)
    logger.info("Wrote %s and %s", gpkg_path, csv_path)
