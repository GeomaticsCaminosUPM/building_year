# Concepts and methodology

(scientific-caveats)=
## Important scientific caveats

1. WSF and GHSL estimate the year a **30 m / 100 m raster cell** was first
   detected as built-up land cover — **not** a cadastral construction
   date. Several nearby buildings sharing a cell will get the same year.
2. WSF (`first_construction_wsf`) and GHSL (`first_construction_ghsl`) are
   kept as **independent** columns; the pipeline never silently picks one
   over the other. A `first_construction_consensus` column is provided
   only when both agree within 10 years, and is a diagnostic, not an
   authoritative result.
3. Small buildings smaller than one raster pixel are flagged
   (`mixed_pixel_flag` for change rasters); their estimates are less
   reliable because the pixel mixes signal from surrounding land cover.
4. The `change_year` field is a **convention**: when only the start/end of
   a persistent break interval is known, `change_year` is set to the
   interval's end year and `change_year_uncertainty` records the interval
   width. When only a first and a last observation exist at all,
   `change_year` is left null and `change_year_status="interval_only"`.
5. `change_type_probable` is a transparent, rule-based heuristic (see
   `building_year/changes/typing.py`), not a calibrated classifier. A
   footprint layer normally does not contain buildings that have since
   been demolished, so `demolition` results should always be manually
   reviewed — they may equally reflect an outdated footprint or a
   demolition-and-rebuild.
6. Landsat MSS is excluded because it lacks the SWIR bands the spectral
   indices require; only Landsat 4/5 TM, 7 ETM+ and 8/9 OLI are used.
7. `change_confidence` is a documented heuristic score in `[0, 1]`, not a
   statistically calibrated probability.


This document describes, precisely, what `building_year` computes: which
remote-sensing products are used, every formula applied to them, and the
rule-based algorithms that turn per-pixel signals into per-building
results. It is meant to be read alongside the module docstrings in
`src/building_year/`, which are the authoritative source for
implementation details — this document summarizes and cross-references
them.

## Methodology

### 1. Scope and interpretation

`building_year` computes two independent things per building:

1. **First urbanization year** — the earliest year a remote-sensing
   product detected built-up land cover at the building's location.
2. **Change history** — whether/when the spectral signal at the building's
   location changed persistently across an annual time series, and a
   heuristic guess at what kind of change it was.

**Neither is a cadastral construction date.** Both are estimates bounded
by the spatial resolution of the underlying rasters (30-100 m) and the
temporal/spectral resolution of the imagery used. Read the caveats in the
[scientific caveats](scientific-caveats) before
interpreting results.

### 2. First-urbanization estimation

Implemented in `building_year.pipeline_urbanization` and
`building_year.rasters`.

#### 2.1 WSF Evolution

- **Source**: [World Settlement Footprint Evolution](https://geoservice.dlr.de/web/maps/wsf.evolution) (DLR, German Aerospace Center).
- **Resolution**: 30 m, global.
- **Values**: each pixel holds the year (1985-2015) the cell was first
  detected as built-up, or `0` for no detection / no data
  (`building_year.rasters.wsf_evolution.WSF_VALID_START_YEAR`,
  `WSF_VALID_END_YEAR`, `WSF_NODATA_VALUE`).
- **Access**: DLR publishes the product as individually downloadable
  Cloud-Optimized GeoTIFF tiles on a fixed 2°×2° longitude/latitude grid,
  named by the tile's south-west corner (e.g. `WSFevolution_v1_-86_8`
  covers `[-86, -84)` × `[8, 10)`). The tile origin for a coordinate is
  `floor(coordinate / 2) * 2`
  (`building_year.rasters.wsf_evolution._tile_origin`). Only the tile(s)
  intersecting the AOI bounding box are downloaded, via windowed HTTP
  range reads (`/vsicurl/`), and mosaicked if the AOI spans more than one
  tile.
- **Sampling**: each building's centroid is sampled; if the centroid falls
  outside the building's own polygon (common for ring-shaped
  `MultiPolygon`s) or lands on NoData, the geometry's guaranteed-interior
  `point_on_surface` is tried instead
  (`building_year.rasters.sampling.sample_raster_at_buildings`).

#### 2.2 GHS-BUILT-S (GHSL)

- **Source**: [GHS-BUILT-S R2023A](https://ghsl.jrc.ec.europa.eu/download.php?ds=bu), Global Human Settlement Layer (JRC, European Commission).
- **Native resolution**: 100 m, Mollweide (EPSG:54009) global grid, one
  raster per 5-year epoch: 1975, 1980, ..., 2020
  (`building_year.rasters.ghsl.GHSL_EPOCHS`). Epochs beyond 2020 are
  projected/future estimates and are excluded by default
  (`include_projected_epochs=False`).
- **Access**: JRC publishes both a global mosaic and small per-tile zip
  archives on a fixed 1,000×1,000 km Mollweide grid, identified as
  `R{row}_C{col}`. `building_year` uses the small tiles (a few MB each)
  rather than the multi-gigabyte global mosaics. The tile containing a
  point is computed from the documented grid origin
  (`_GRID_ORIGIN_X=-18,041,000 m`, `_GRID_ORIGIN_Y=9,020,000 m`, tile size
  `1,000,000 m`):

  ```text
  col = floor((x - GRID_ORIGIN_X) / TILE_SIZE) + 1
  row = floor((GRID_ORIGIN_Y - y) / TILE_SIZE) + 1
  ```

  where `(x, y)` is the point reprojected to Mollweide
  (`building_year.rasters.ghsl._tiles_covering_bounds`).
- **Reclassification**: the reference methodology calls a 100×100 m cell
  "built" when more than 1,000 m² (10%) of its 10,000 m² area is built-up
  surface. `building_year` generalizes this to its underlying intent — a
  **10% built-fraction threshold**
  (`building_year.rasters.ghsl.GHSL_BUILT_FRACTION_THRESHOLD = 0.10`) —
  computed against each raster's *actual* cell area
  (`building_year.rasters.ghsl.cell_area_m2`), so the rule is resolution-
  independent.
- **First epoch detection**: for each building, the first epoch (in
  ascending order) whose built-surface value exceeds the threshold is
  taken as `first_construction_ghsl`, with `ghsl_first_period` recording
  the 5-year interval label (e.g. `"1990_1995"`). Persistence across
  subsequent epochs is **not** separately re-verified beyond that first
  detection — a simplification relative to the fuller reference
  methodology, which also cross-checks a cumulative-sum procedure; this is
  noted as a known limitation rather than silently implemented.

#### 2.3 Comparing WSF and GHSL

`building_year.pipeline_urbanization.estimate_first_urbanization` keeps
`first_construction_wsf` and `first_construction_ghsl` as independent
columns and never substitutes one for the other. When both are valid:

```text
first_construction_difference = abs(first_construction_wsf - first_construction_ghsl)

construction_date_agreement =
    "strong"   if difference <= 5
    "moderate" if 6 <= difference <= 10
    "weak"     if difference > 10
    "unavailable" if either value is missing
```

`first_construction_consensus` is populated **only** when agreement is
`strong` or `moderate`, as `min(wsf, ghsl)` (the earlier of the two
estimates); it is left null on `weak`/`unavailable` agreement rather than
guessing. `first_construction_year`, the field the map colors by default,
prefers `first_construction_wsf` and falls back to
`first_construction_ghsl` only when WSF has no value.

### 3. Change detection

Implemented in `building_year.pipeline_changes`, `building_year.imagery`,
`building_year.indices`, and `building_year.changes`.

#### 3.1 Area of interest and CRS

The AOI is the convex hull of all input building footprints, buffered by
`PipelineConfig.buffer_m` (default 300 m)
(`building_year.footprints.aoi.compute_area_of_interest`). All metric
operations (buffering, pixel sizing, zonal statistics) are performed in an
automatically estimated UTM zone, never in degrees:

```text
zone = floor((longitude + 180) / 6) + 1
epsg = 32600 + zone   (northern hemisphere)
epsg = 32700 + zone   (southern hemisphere)
```

(`building_year.crs.estimate_utm_epsg`, using the AOI centroid.)

#### 3.2 Imagery acquisition

- **Backend**: [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/) STAC API
  (`building_year.imagery.stac_client`), queried via `pystac-client` with
  asset URLs signed through `planetary-computer`. An optional
  subscription key (see `API_KEYS.md`) raises the
  unauthenticated rate limit.
- **Landsat**: Collection 2 Level-2 Surface Reflectance
  (`landsat-c2-l2`). Only sensors carrying all bands required by the
  indices below are used — Landsat 4/5 TM, 7 ETM+, 8/9 OLI. Landsat 1-3
  MSS is excluded (no SWIR bands)
  (`building_year.imagery.landsat._EXCLUDED_PLATFORMS`). Default max
  cloud cover: 30%.
- **Sentinel-2**: Level-2A Surface Reflectance (`sentinel-2-l2a`). Default
  max cloud cover: 20%. Band `nir` is deliberately mapped to **B8A**, not
  the wider 10 m B08, because B8A is spectrally closer to the Landsat NIR
  band the harmonized formulas assume
  (`building_year.imagery.sentinel2.SENTINEL2_BAND_MAP`).

#### 3.3 Band harmonization

Common names used throughout, regardless of sensor:

| Common name | Landsat (TM/ETM+/OLI) | Sentinel-2 |
|---|---|---|
| `green` | `green` | B03 |
| `red` | `red` | B04 |
| `nir` | `nir08` | B8A |
| `swir1` | `swir16` | B11 |
| `swir2` | `swir22` | B12 |

#### 3.4 Cloud/shadow/snow masking

- **Landsat**: `QA_PIXEL` bits 1-5 (dilated cloud, cirrus, cloud, cloud
  shadow, snow) mark a pixel invalid
  (`building_year.imagery.composites._LANDSAT_QA_BAD_BITS`).
- **Sentinel-2**: Scene Classification (`SCL`) classes 0, 1, 3, 8, 9, 10,
  11 (no data, saturated/defective, cloud shadow, cloud medium/high
  probability, thin cirrus, snow/ice) mark a pixel invalid
  (`building_year.imagery.composites._SENTINEL2_SCL_BAD_CLASSES`).

Masked pixels are set to `NaN`, never to `0` — a `0` surface-reflectance
value is a real (if unusual) observation, not the same thing as "no data."

#### 3.5 Reflectance scaling

- **Landsat Collection 2 Level-2**: `reflectance = DN * 0.0000275 - 0.2`.
- **Sentinel-2 L2A**: `reflectance = DN / 10000`.

#### 3.6 Annual compositing

For each calendar year, all valid (post-mask) observations are reduced
with a per-pixel **median** (`building_year.imagery.composites.build_annual_composites`).
A year is only kept if at least `minimum_clear_observations` (default 2)
valid observations cover a given pixel; years with insufficient coverage
are dropped and logged rather than filled by interpolation.

#### 3.7 Spectral indices

Implemented in `building_year.indices.formulas`, identically shaped for
both sensor families via the harmonized band names above. All are
normalized-difference-style ratios, protected against division by zero
with a small epsilon (`DIVISION_EPSILON = 1e-10`) and clipped to
`[-1, 1]`.

**Primary indices** (always computed):

```text
MNDWI    = (green - swir1) / (green + swir1)
UI       = (swir2 - nir)   / (swir2 + nir)
VrNIR-BI = (red - nir)     / (red + nir)
VgNIR-BI = (green - nir)   / (green + nir)
```

**Optional indices** (disabled by default; not computed by the pipeline
today but available in `building_year.indices.formulas` for direct use):

```text
NDBI = (swir1 - nir) / (swir1 + nir)

IBI:
  A = 2 * swir1 / (swir1 + nir)
  B = nir / (nir + red) + green / (green + swir1)
  IBI = (A - B) / (A + B)
```

`MNDWI` separates water; `UI`, `VrNIR-BI` and `VgNIR-BI` respond to
impervious/built-up surfaces from different band combinations, giving the
multi-index agreement check in §3.9 something to actually agree or
disagree on.

#### 3.8 Year-over-year differencing

For each pair of consecutive available years (`building_year.changes.difference.annual_index_differences`):

```text
signed_difference   = index[year_end] - index[year_start]
absolute_difference = abs(signed_difference)
interval_years       = year_end - year_start   # recorded explicitly
```

The 95th and 99th percentiles of each absolute-difference layer (over all
valid AOI pixels) are recorded as diagnostics.

#### 3.9 Per-pixel change score

For each interval (`building_year.changes.scoring.combined_change_score`):

1. Each primary index's absolute difference is **robustly standardized**
   using the median and median absolute deviation (MAD) of all valid AOI
   pixels, which is far less sensitive to a handful of extreme
   cloud/shadow-residual pixels than mean/standard-deviation:

   ```text
   z = (value - median) / (MAD * 1.4826)
   ```

   (`1.4826` scales MAD to be comparable to a normal distribution's
   standard deviation.)
2. A pixel "supports" change on an index when its `z` exceeds that
   index's 99th-percentile threshold (`reference_percentile=99`,
   configurable).
3. `combined_score` = mean of the standardized values across indices.
4. `supporting_index_count` = how many indices exceeded their threshold.
5. A pixel is flagged as change evidence (`change_flag`) when either
   `supporting_index_count >= minimum_supporting_indices` (default 2), or
   a single index's `z` exceeds `single_index_strong_z` (default 6.0) and
   `allow_single_index_strong_change` is enabled (default) — i.e. very
   strong single-index evidence can still count, but ordinary evidence
   needs multi-index agreement.

#### 3.10 Aggregation to buildings

`building_year.changes.aggregate.aggregate_change_score_per_building`
rasterizes **all** buildings at once into a single label raster
(`rasterio.features.rasterize`, `all_touched=True`) and computes
per-building statistics with vectorized NumPy/pandas grouping — not a
per-building loop, which would not scale past a few thousand buildings.
Per building/interval:

- `valid_pixel_count`, `valid_fraction`
- `changed_pixel_count`, `changed_pixel_fraction`
- `maximum_change_score`, `mean_change_score`, `percentile_95_change_score`
- `supporting_index_count` (max over the building's pixels)
- `mixed_pixel_flag` — set when the building's area is smaller than one
  pixel of the change raster, flagging that its evidence is diluted by
  surrounding land cover.

#### 3.11 Change year selection

`building_year.changes.year_selection.select_change_year` builds a
per-building time series of `percentile_95_change_score` across all
intervals and looks for the **largest persistent break**:

1. Optional centered moving-average smoothing (`smoothing_window`,
   default 3 intervals).
2. Candidate intervals are those where `changed_pixel_fraction >=
   minimum_changed_pixel_fraction` (default 0.10).
3. Among candidates, a break is "persistent" if at least
   `minimum_persistent_years` (default 2) of the following intervals are
   also candidates.
4. The persistent candidate with the highest smoothed score is selected.

The result is intentionally not a single confident year:

- `change_year` — the interval's **end** year (a documented convention,
  not a claim of exact timing).
- `change_interval_start` / `change_interval_end` — the actual bracket.
- `change_year_uncertainty` — the interval width in years.
- `change_year_status` — `"resolved"` (a persistent break was found),
  `"no_change"` (no candidate interval), or `"interval_only"` (fewer than
  two intervals exist at all, e.g. only a first and last observation —
  change can still be flagged, but no year is asserted).
- `change_confidence` — `magnitude / (magnitude + 3.0)`, clipped to
  `[0, 1]`, where `magnitude` is the selected break's smoothed score. This
  is a documented heuristic, not a statistically calibrated probability.

#### 3.12 Change type classification

`building_year.changes.typing.classify_change_type` applies transparent,
threshold-based rules using the Urban Index (`UI`) before/after the
selected break (`built_threshold = 0.0`,
`significant_change_threshold = 0.08`):

```text
insufficient_data  if valid_pixel_count < 1 or change_detected is unknown
no_change          if change_detected is False
indeterminate      if UI before/after is unavailable, or |delta UI| < 0.08,
                    or no index supported the change
new_construction   if UI was <= 0 before, > 0 after, and delta > 0
demolition         if UI was > 0 before, <= 0 after, and delta < 0
rehabilitation      if UI stays > 0 both before and after, with >= 2
                    supporting indices
indeterminate      (fallback) anything else
```

A `demolition` result is a **flag for manual review**, not a confirmed
fact: a footprint layer typically does not contain buildings that have
already been demolished, so this classification more often indicates an
outdated footprint, a demolition-and-rebuild, or a registration/shadow
artifact.

### 4. Map coloring

Implemented in `building_year.maps`.

- Years are mapped to colors with matplotlib's **viridis** colormap,
  linearly scaled between the minimum and maximum valid year present in
  the data (`building_year.maps.colors.year_to_hex_color`). Missing data
  is a fixed neutral grey (`#999999`), never part of the gradient.
- In "last change year" mode, a building with **no detected change**
  (`change_year` is null) is colored by its own **first-urbanization**
  year instead of the flat no-data grey — a building that hasn't changed
  still has a meaningful age, and showing it as blank grey would make
  most of a typical map disappear, since the majority of buildings in any
  study area usually show no detected change. Only a building with
  neither a valid change year *nor* a valid first-urbanization year falls
  through to the no-data color. If a dataset has **no** valid
  `change_year` values at all (e.g. the pipeline was run with
  `assign="first_urbanization"` only), every building in this mode takes
  that fallback, in which case both the mode's radio-button label and the
  legend say so explicitly (`building_year.maps.builder._build_combined_layer`).
- The legend (`building_year.maps.legend`) always shows the gradient and
  the active mode's min/max years, updating when the color-mode radio
  changes — the gradient image itself is shared across modes, since a
  colormap's color stops do not depend on the data domain, only the
  numeric labels drawn next to it do.

### 5. Primary sources

| Product | Provider | Link |
|---|---|---|
| WSF Evolution | DLR | <https://geoservice.dlr.de/web/maps/wsf.evolution> |
| GHS-BUILT-S R2023A | JRC / European Commission | <https://ghsl.jrc.ec.europa.eu/download.php?ds=bu> |
| Landsat Collection 2 Level-2 | USGS, via Planetary Computer | <https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2> |
| Sentinel-2 Level-2A | Copernicus / ESA, via Planetary Computer | <https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a> |
| Planetary Computer STAC API | Microsoft | <https://planetarycomputer.microsoft.com/> |

## Final year columns

`building_year.assign_years()` produces `first_construction_year`, `last_modification_year`,
`year` (the most recent of the two, NaN-safe) and `year_source`.

- Buildings with a valid `cadaster_year` (input column, or a provider registered with
  `register_cadaster_year_provider`; `cadaster_first_construction_year` wins if present) use it as
  `first_construction_year`; remote sensing is skipped for them.
- Next, buildings with a valid `survey_year` (or `survey_first_construction_year`) use that, with
  `year_source = "survey"` and `survey_last_modification_year` as their last modification.
- Others: first construction is WSF Evolution, else GHSL; last modification is the detected
  `change_year` when it is later than the first construction year.
- Years outside 1000..current year are invalid.
