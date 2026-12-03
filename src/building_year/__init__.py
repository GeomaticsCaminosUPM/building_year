"""building_year: assign first-urbanization and change years to buildings.

Given building footprints (a vector file, a GeoDataFrame, or just an AOI
for which footprints are downloaded automatically), this package estimates, per building:

- A first-urbanization year from WSF Evolution and/or GHS-BUILT-S (GHSL),
  two independent global remote-sensing products (see
  :mod:`building_year.pipeline_urbanization`).
- Whether/when a detectable change occurred, using an annual Landsat +
  Sentinel-2 spectral-index time series (see
  :mod:`building_year.pipeline_changes`).

If no footprints are given they are downloaded with ``footprint_downloaders``
(Overture > OSM > Microsoft). All remote-sensing products
(WSF Evolution, GHSL, Landsat, Sentinel-2) are downloaded on demand,
cropped to the buffered convex hull of the input footprints.

See :func:`building_year.pipeline.run_pipeline` for the main entry point.
"""

from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline
from building_year.rasters.year_raster import year_raster
from building_year.years import (
    assign_years,
    clear_cadaster_year_providers,
    compose_years,
    register_cadaster_year_provider,
)

__all__ = [
    "run_pipeline",
    "PipelineConfig",
    "assign_years",
    "year_raster",
    "compose_years",
    "register_cadaster_year_provider",
    "clear_cadaster_year_providers",
]
