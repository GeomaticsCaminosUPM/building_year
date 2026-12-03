# Public API summary

Every public module, function and class of `building_year`, organized by
subpackage. Full parameter/return documentation lives in each function's
Google-style docstring in the source — this page is a navigable summary,
not a replacement for reading the code.

## Top-level

### `building_year.config.PipelineConfig`

```python
@dataclass
class PipelineConfig:
    assign: Literal["first_urbanization", "changes", "both"] = "both"
    buffer_m: float = 300.0
    start_year: int | None = None
    end_year: int | None = None
    landsat_resolution_m: float = 30.0
    sentinel2_diagnostic_resolution_m: float = 10.0
    max_cloud_cover_landsat: float = 30.0
    max_cloud_cover_sentinel2: float = 20.0
    minimum_changed_pixel_fraction: float = 0.10
    minimum_persistent_years: int = 2
    overwrite: bool = False
```

User-facing configuration for a pipeline run. See
[concepts](../concepts.md) for what each threshold controls.

### `building_year.pipeline.run_pipeline`

```python
def run_pipeline(
    footprints_path: str | Path | GeoDataFrame | None,
    output_dir: str | Path,
    config: PipelineConfig | None = None,
    id_field: str | None = None,
) -> geopandas.GeoDataFrame
```

The main entry point: loads footprints (or, if `footprints_path` is `None`, downloads them for `aoi` with `footprint_downloaders`; extra args `aoi`, `sources`), computes the AOI, runs
first-urbanization estimation and/or change detection per `config.assign`,
writes `buildings_first_construction_changes.gpkg` and
`buildings_results.csv` to `output_dir`, builds the interactive map, and
returns the results GeoDataFrame.

### `building_year.pipeline_urbanization.estimate_first_urbanization`

```python
def estimate_first_urbanization(
    footprints: geopandas.GeoDataFrame,
    aoi_geometry_wgs84: shapely.Geometry,
    cache_dir: str | Path,
    overwrite: bool = False,
) -> geopandas.GeoDataFrame
```

Attaches WSF- and GHSL-based columns (see
[Concepts §2](../concepts.md)) to
`footprints`. Callable directly if you only want first-urbanization
estimates without running the full pipeline.

### `building_year.pipeline_changes.detect_changes`

```python
def detect_changes(
    footprints: geopandas.GeoDataFrame,
    aoi_geometry_wgs84: shapely.Geometry,
    cache_dir: str | Path,
    start_year: int | None = None,
    end_year: int | None = None,
    landsat_resolution_m: float = 30.0,
    max_cloud_cover_landsat: float = 30.0,
    max_cloud_cover_sentinel2: float = 20.0,
    minimum_changed_pixel_fraction: float = 0.10,
    minimum_persistent_years: int = 2,
) -> geopandas.GeoDataFrame
```

Attaches change-detection columns (see
[Concepts §3](../concepts.md)) to `footprints`.
Callable directly if you only want change detection.

### `building_year.api_keys`

- `load_api_keys() -> dict[str, str]` — reads `api_keys.json` from the
  repository root, if present.
- `configure_planetary_computer_key() -> bool` — applies a
  `"planetary_computer"` key from that file to the `planetary_computer`
  SDK. See `API_KEYS.md`.

### `building_year.crs.estimate_utm_epsg`

```python
def estimate_utm_epsg(geometry: shapely.Geometry) -> int
```

Estimates a UTM EPSG code from a geometry's centroid (see
[Concepts §3.1](../concepts.md)).

## `building_year.footprints`

- `load_building_footprints(path, id_field=None, aoi=None, sources=None, cache_dir=None) -> GeoDataFrame` — loads (or downloads, when `path` is `None`)
  a user-supplied vector file (GeoPackage/GeoJSON/Shapefile/GeoParquet),
  keeps only `Polygon`/`MultiPolygon` geometries, repairs invalid ones,
  reprojects to EPSG:4326, and ensures a unique `building_id` column.
- `compute_area_of_interest(footprints, buffer_m=300.0) -> shapely.Geometry` —
  the convex hull of all footprints, buffered by `buffer_m` meters in an
  auto-estimated UTM zone, returned in EPSG:4326.

## `building_year.rasters`

- `download_wsf_evolution(aoi_geometry_wgs84, cache_dir, overwrite=False) -> Path | None`
- `download_ghsl_epochs(aoi_geometry_wgs84, cache_dir, epochs=GHSL_EPOCHS, include_projected_epochs=False, overwrite=False) -> dict[int, Path]`
- `building_year.rasters.sampling.sample_raster_at_buildings(footprints, raster_path, valid_min=None, valid_max=None, nodata_values=(0,)) -> GeoDataFrame`
  — per-building `pixel_value`/`valid`/`sampling_method` columns.
- `building_year.rasters.ghsl.cell_area_m2(raster_path) -> float`
- `building_year.rasters.download.download_and_crop_cog(url, aoi_geometry_wgs84, destination, overwrite=False, vsi_path=None) -> Path | None`
  and `download_and_crop_multi_tile(sources, aoi_geometry_wgs84, destination, overwrite=False) -> Path | None`
  — the generic windowed-download/crop/mosaic helpers WSF and GHSL are
  built on.

## `building_year.imagery`

- `open_planetary_computer_catalog() -> pystac_client.Client`
- `search_landsat_items(catalog, aoi_geometry_wgs84, start_year, end_year, max_cloud_cover=30.0, seasonal_window=(1, 12)) -> list[pystac.Item]`
- `search_sentinel2_items(catalog, aoi_geometry_wgs84, start_year, end_year, max_cloud_cover=20.0, seasonal_window=(1, 12)) -> list[pystac.Item]`
- `build_annual_composites(items, band_map, aoi_geometry_wgs84, resolution_m, crs_epsg, sensor_family, ...) -> dict[int, xarray.Dataset]`
- Constants: `LANDSAT_BAND_MAP`, `SENTINEL2_BAND_MAP`, `LANDSAT_COLLECTION`,
  `SENTINEL2_COLLECTION`.

## `building_year.indices`

- `compute_indices(composite, include_optional=False) -> xarray.Dataset` —
  see [Concepts §3.7](../concepts.md).
- `building_year.indices.formulas`: pure functions `mndwi`, `ui`,
  `vr_nir_bi`, `vg_nir_bi`, `ndbi`, `ibi`, each accepting plain arrays or
  `xarray.DataArray`s of matching shape, plus `DIVISION_EPSILON`.

## `building_year.changes`

- `annual_index_differences(indices_by_year, diagnostic_percentiles=(95, 99)) -> list[YearInterval]`
- `combined_change_score(interval, reference_percentile=99, minimum_supporting_indices=2, single_index_strong_z=6.0, allow_single_index_strong_change=True) -> xarray.Dataset`
- `aggregate_change_score_per_building(footprints, change_score, raster_crs_epsg, pixel_size_m) -> pandas.DataFrame`
- `select_change_year(years, scores, changed_fractions, minimum_changed_pixel_fraction=0.10, minimum_persistent_years=2, smoothing_window=3) -> ChangeYearResult`
- `classify_change_type(inputs: ChangeTypeInputs) -> str` — one of
  `CHANGE_TYPES`.

Dataclasses: `YearInterval`, `ChangeYearResult`, `ChangeTypeInputs`.

## `building_year.maps`

- `build_map(footprints, mode="both", first_urbanization_field="rs_firstConstructionYear", last_change_field="rs_changeYear", change_years_field="rs_changeYears", default_basemap_key="google_hybrid", zoom_start=16) -> folium.Map`
  — the top-level map builder; see [Concepts §4](../concepts.md).
- `save_map(fmap, output_path) -> Path`
- `building_year.maps.basemaps.BASEMAPS` — tuple of `BasemapDefinition`
  (Google Hybrid, Google Satellite, Esri World Imagery, CartoDB Positron)
  and `get_basemap(key) -> BasemapDefinition`.
- `building_year.maps.colors`: `year_to_hex_color`, `build_year_color_lookup`,
  `has_valid_years`, `viridis_gradient_data_uri`, `NO_DATA_COLOR`.
- `building_year.maps.legend.build_legend_html(initial_title, initial_min, initial_max) -> str`
- `building_year.maps.controls.build_control_script(...) -> str` — generates
  the injected JS for the basemap dropdown, opacity slider, color-mode
  radios, legend updates, click-popups, and the chunked building-data
  loader; see the module docstring for every parameter.

## `building_year.logging_utils`

- `get_logger(name, level=logging.INFO) -> logging.Logger` — used by every
  module for consistently formatted progress/warning output.
