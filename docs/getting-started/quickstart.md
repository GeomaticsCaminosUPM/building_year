# Quickstart

A part of Panama City. Footprints are downloaded.

```python
from building_year import PipelineConfig, run_pipeline

aoi = (-79.5279, 8.9628, -79.4918, 9.0035)  # EPSG:4326 bbox
gdf = run_pipeline(None, "output", aoi=aoi, config=PipelineConfig(assign="first_urbanization"))
```

With your own footprints and both estimates.

```python
config = PipelineConfig(assign="both", buffer_m=300.0, start_year=2000, end_year=2023)
gdf = run_pipeline("my_buildings.gpkg", "output", config=config)
```

`assign` is `first_urbanization`, `changes` or `both`. The other settings are in
[`PipelineConfig`](../api/building_year/config.md).

The outputs are in `output/`, the downloads in `output/cache/` and are reused.
The [example notebook](../examples/san_francisco_panama.ipynb) downloads several data sets, so the first run takes a while.
