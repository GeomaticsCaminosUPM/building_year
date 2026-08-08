"""building_year: assign first-urbanization and change years to buildings.

Given a user-supplied vector file of building footprint polygons, this
package estimates, per building:

- A first-urbanization year from WSF Evolution and/or GHS-BUILT-S (GHSL),
  two independent global remote-sensing products (see
  :mod:`building_year.pipeline_urbanization`).
- Whether/when a detectable change occurred, using an annual Landsat +
  Sentinel-2 spectral-index time series (see
  :mod:`building_year.pipeline_changes`).

Building footprints are never downloaded by this package; they must always
be supplied as a local vector file. All other remote-sensing products
(WSF Evolution, GHSL, Landsat, Sentinel-2) are downloaded on demand,
cropped to the buffered convex hull of the input footprints.

See :func:`building_year.pipeline.run_pipeline` for the main entry point.
"""

from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline

__all__ = ["run_pipeline", "PipelineConfig"]
