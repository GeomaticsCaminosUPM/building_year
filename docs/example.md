# Example: San Jose, Costa Rica

`examples/san_jose_example.py` runs the full pipeline against the sample
building footprint layer at
`examples/data/SanJose/san_jose_esquivel.gpkg` (93,044 buildings) and
writes every output under `examples/output/SanJose/`.

## Running it

```bash
uv sync
uv run python examples/san_jose_example.py
```

This performs real network downloads — WSF Evolution and GHSL rasters
cropped to the area of interest, plus a Landsat + Sentinel-2 STAC search
and annual compositing for 2000-2023 — and can take a while (tens of
minutes) and transfer a non-trivial amount of data on a first run.
Results are cached under `examples/output/SanJose/cache/`, organized as:

```text
examples/output/SanJose/
    buildings_first_construction_changes.gpkg   # full results, all columns
    buildings_results.csv                         # same, without geometry
    interactive_map.html                            # open in a browser
    cache/
        wsf/wsf_evolution_aoi.tif                     # cropped WSF raster
        ghsl/ghsl_built_s_{epoch}_aoi.tif             # cropped GHSL rasters, per epoch
```

Only the small cropped rasters are cached — raw full-tile downloads (e.g.
GHSL's per-tile zip archives) are discarded once cropped, and re-running
the example reuses the cache instead of re-downloading (unless
`PipelineConfig(overwrite=True)`).

## The example script

```python
from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline

config = PipelineConfig(
    assign="both",       # "first_urbanization", "changes", or "both"
    buffer_m=300.0,
    start_year=2000,
    end_year=2023,
)
run_pipeline(FOOTPRINTS_PATH, OUTPUT_DIR, config=config)
```

See [api_reference.md](api_reference.md#building_yearpipelinerun_pipeline)
for every `PipelineConfig` option, and
[methodology.md](methodology.md) for what each one controls.

## Results on this dataset

From the last full run (24-year change-detection window, both products
enabled):

- **First urbanization**: 92,737 / 93,044 buildings received a WSF year
  (the large majority saturate at 1985, WSF's earliest observation year —
  San Jose's urban core predates the product's coverage, which is expected,
  not a bug) and a GHSL estimate. Agreement between the two independent
  sources: `moderate` for 81,609 buildings, `strong` for 4,426, `weak` for
  5,772, `unavailable` for 1,237.
- **Change detection**: 1,029 / 93,044 buildings were flagged
  `change_detected=True`; all were classified `indeterminate` rather than
  forced into `new_construction`/`demolition`/`rehabilitation`, since the
  evidence for those more specific classes didn't clear the thresholds in
  [methodology.md §3.12](methodology.md#312-change-type-classification).

## The interactive map

`interactive_map.html` (checked into this example's output directory —
see the top-level `.gitignore`, which excludes every other generated file
but keeps this one) is a single self-contained file; open it directly in
a browser, no server required.

![San Jose interactive map, colored by last change year (buildings with no detected change fall back to their first-urbanization color)](images/san_jose_map.jpg)

Its layer-control panel (top right) lets you:

- Toggle **Color by: first urbanization year** / **Color by: last change
  year**, which recolors all ~93k buildings client-side without loading a
  second copy of the data.
- Pick the **background map**: Google Hybrid, Google Satellite, Esri
  World Imagery, or CartoDB Positron (streets).
- Adjust **background opacity**.
- Drag the **change year slider** — leftmost is "no year selected";
  moving it to a specific year outlines every building that changed that
  year in red, regardless of which fill-color mode is active.

The bottom-left panel is the color legend for whichever mode is active,
always visible, with a grey swatch marking "no data."

Click any building for a popup with its ID and computed years. Building
data streams into the map in chunks (with a progress line) rather than
all at once, so the page stays responsive even at city scale — see
[methodology.md §4](methodology.md#4-map-coloring) and the
`building_year.maps.controls` module docstring for why.
