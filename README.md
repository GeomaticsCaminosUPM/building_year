# building_year

Assigns, to every polygon in a user-supplied building footprint layer:

- A **first-urbanization year**, estimated independently from two global
  remote-sensing products: **WSF Evolution** (DLR) and **GHS-BUILT-S /
  GHSL** (JRC).
- A **change history**: whether a detectable change occurred, in which
  year(s), and the most probable type of change (`new_construction`,
  `demolition`, `rehabilitation`, `indeterminate`), estimated from an
  annual Landsat + Sentinel-2 spectral-index time series.
- An interactive **folium map** coloring every building by either year,
  with a background-map dropdown, an opacity slider, and a year slider
  that highlights buildings that changed in the selected year.

If you do not supply footprints, they are **downloaded automatically** for
your AOI with [`footprint_downloaders`](https://github.com/GeomaticsCaminosUPM/footprint_downloaders)
(Overture > OSM > Microsoft, gaps filled by lower-ranked sources). Every other
product (WSF, GHSL, Landsat, Sentinel-2) is downloaded on demand and cropped to
the buffered convex hull of the footprints, so bandwidth and memory use scale
with the study area.

```python
from building_year import run_pipeline, PipelineConfig

# From an AOI (footprints downloaded for you)
gdf = run_pipeline(None, "output", aoi=(-79.5279, 8.9628, -79.4918, 9.0035),
                   config=PipelineConfig(assign="first_urbanization"))
# Or from your own file / GeoDataFrame
gdf = run_pipeline("footprints.gpkg", "output")
```

Quick start notebook: [examples/san_francisco_panama.ipynb](examples/san_francisco_panama.ipynb)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/GeomaticsCaminosUPM/building_year/blob/main/examples/san_francisco_panama.ipynb)

## Documentation

Full documentation (concepts and methodology, API reference, examples):
**<https://geomaticscaminosupm.github.io/building_year/>**. Build it locally
with `uv sync --group docs && uv run sphinx-build -b html docs site`.

## Important scientific caveats

Read before trusting the output:

1. WSF and GHSL estimate the year a **30 m / 100 m raster cell** was first
   detected as built-up land cover, **not** a cadastral construction
   date. Several nearby buildings sharing a cell will get the same year.
2. WSF (`wsf_firstConstructionYear`) and GHSL (`ghsl_firstConstructionYear`) are
   kept as **independent** columns. The pipeline never silently picks one
   over the other. A `rs_firstConstructionConsensus` column is provided
   only when both agree within 10 years, and is a diagnostic, not an
   authoritative result.
3. Small buildings smaller than one raster pixel are flagged
   (`mixed_pixel_flag` for change rasters). Their estimates are less
   reliable because the pixel mixes signal from surrounding land cover.
4. The `rs_changeYear` field is a **convention**: when only the start/end of
   a persistent break interval is known, `rs_changeYear` is set to the
   interval's end year and `rs_changeYearUncertainty` records the interval
   width. When only a first and a last observation exist at all,
   `rs_changeYear` is left null and `rs_changeYearStatus="interval_only"`.
5. `rs_changeTypeProbable` is a transparent, rule-based heuristic (see
   `building_year/changes/typing.py`), not a calibrated classifier. A
   footprint layer normally does not contain buildings that have since
   been demolished, so `demolition` results should always be manually
   reviewed: they may equally reflect an outdated footprint or a
   demolition-and-rebuild.
6. Landsat MSS is excluded because it lacks the SWIR bands the spectral
   indices require. Only Landsat 4/5 TM, 7 ETM+ and 8/9 OLI are used.
7. `rs_changeConfidence` is a documented heuristic score in `[0, 1]`, not a
   statistically calibrated probability.

## Project layout

```
src/building_year/
    footprints/          # user footprint loading + AOI computation
    rasters/              # WSF Evolution + GHSL download and sampling
    imagery/               # Landsat/Sentinel-2 STAC search + annual composites
    indices/                # spectral index formulas (MNDWI, UI, VrNIR-BI, VgNIR-BI, ...)
    changes/                # differencing, scoring, aggregation, year/type selection
    maps/                    # folium interactive map (this task's "maps" subpackage)
    config.py, pipeline.py, pipeline_urbanization.py, pipeline_changes.py
examples/
    san_francisco_panama.ipynb
    data/panama_aoi.geojson
tests/
```

## Code quality

`building_year.code_quality.code_quality_column(gdf["year"], country, code_years)` gives `codeQuality` (`pre-code`, `low-code`, `medium-code`, `high-code`). Defaults exist for Costa Rica, the Dominican Republic and Guatemala. Pass your own start years for any country. Without a table the column is empty. See the concepts page.

## Naming conventions

Input: `cadaster_year` (or `cadaster_firstConstructionYear`), `cadaster_lastModificationYear`, `survey_year` (or `survey_firstConstructionYear`), `survey_lastModificationYear` and an `id` column. Output: `rs_firstConstructionYear`, `rs_lastModificationYear`, `year` and `yearSource` (`cadaster`, `survey`, `remote_sensing`, `none`), the per-source `wsf_firstConstructionYear` / `ghsl_firstConstructionYear` with `rs_firstConstructionDifference` and `rs_constructionDateAgreement`, and the `change_*` columns. Source columns elsewhere follow `<source>_<quantity>` (`survey_`, `cadaster_`, `photo_`, ...). [Full list](https://geomaticscaminosupm.github.io/building_year/naming.html).

## Installation

Install from GitHub (pip or uv):

```bash
pip install git+https://github.com/GeomaticsCaminosUPM/building_year
uv add git+https://github.com/GeomaticsCaminosUPM/building_year
```

This project uses [uv](https://docs.astral.sh/uv/) for dependency
management.

```bash
uv sync
```

No API key is required. Optionally, add a Planetary Computer subscription
key to raise the imagery-search rate limit. See [API_KEYS.md](API_KEYS.md).

## Running the example

```bash
uv run --with jupyterlab jupyter lab examples/san_francisco_panama.ipynb
```

This downloads WSF Evolution, GHSL and Landsat/Sentinel-2 imagery cropped
to the example area, which can take a while and transfer a
noticeable amount of data on the first run (results are cached under
`examples/output/cache`). Outputs are written to
`examples/output/`:

- `buildings_first_construction_changes.gpkg`, `buildings_results.csv`, `year_raster.tif` (30 m raster over the whole AOI with the latest construction or modification year)
- `interactive_map.html`: open in a browser
- `cache/`: cropped raster cache, reused on subsequent runs

## Using the package directly

```python
from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline

config = PipelineConfig(assign="both", buffer_m=300.0, start_year=2000, end_year=2023)
results = run_pipeline("my_buildings.gpkg", "output_dir", config=config)
```

Set `config.assign` to `"first_urbanization"`, `"changes"`, or `"both"` to
control which product(s) are computed.

## The interactive map

`building_year.maps.build_map` produces a single self-contained HTML file.
Its layer-control panel (top right) lets you:

- Toggle which year colors the polygons: **first urbanization year** or
  **last change year** (checkboxes).
- Pick the **background map** from a dropdown: Google Hybrid, Google
  Satellite, Esri World Imagery, or CartoDB Positron.
- Adjust the **background opacity** with a slider.
- Drag the **change year slider**. The leftmost position means "no year
  selected". Moving it to a specific year outlines every building whose
  `rs_changeYears` list includes that year in red.

## Testing

```bash
uv run pytest
```

Tests cover pure logic (spectral index formulas, UTM zone estimation, AOI
buffering, footprint loading/repair, change-type rules, change-year
selection, map color scale, and map HTML structure) and do not require
network access.

## License and attribution

This project is licensed under the European Union Public Licence v1.2
(EUPL-1.2). See [LICENSE](LICENSE).

Downloaded products carry their own licenses/attribution requirements:
WSF Evolution (DLR), GHS-BUILT-S (JRC/EC, CC BY 4.0), Landsat Collection 2
(USGS, public domain), Sentinel-2 (Copernicus, free/open), and the
background map tiles (Google terms of service for Google layers, ODbL for
CARTO/OpenStreetMap attribution for the street basemap, Esri terms for World Imagery). Review each provider's terms
before using outputs beyond development/research.
