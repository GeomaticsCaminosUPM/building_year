# Changelog

## Unreleased

- **Breaking:** columns follow the new convention (camelCase, `rs_` for remote sensing): `first_construction_year` -> `rs_firstConstructionYear`, `last_modification_year` -> `rs_lastModificationYear`, `year_source` -> `yearSource`, `change_*` -> `rs_change*`, `first_construction_wsf/ghsl` -> `wsf_/ghsl_firstConstructionYear`, `cadaster_/survey_first_construction_year` -> `..._firstConstructionYear` (likewise last modification). Old input names are renamed with a warning. `rs_firstConstructionYear` / `rs_lastModificationYear` now hold only remote-sensing values (empty where a cadaster or survey year decided). `year` and `yearSource` carry the tier rule.
- New `building_year.year_raster(cache_dir, out_path, aoi=...)`: a 30 m raster over the whole AOI with the latest of the first construction (WSF Evolution, GHSL fallback) and the last modification year (per-pixel change flags). `run_pipeline` writes `year_raster.tif`. `detect_changes(..., change_raster_path=)` writes the per-pixel last change year.

- Field survey years: `survey_year` (or `survey_firstConstructionYear`) and `survey_lastModificationYear` rank between the cadaster and remote sensing (`year_source = "survey"`, no remote sensing for those buildings). `cadaster_firstConstructionYear` is read and wins over `cadaster_year`.

- New documentation page *Naming conventions* (`docs/naming.rst`): input columns, final year columns, per-source and change-detection columns.

- Example notebook: the first code cell after the install defines `OUTPUT = Path("output")` and every file the notebook writes (`work/`, `cache/`, `years.gpkg`, `years_map.html`) goes below it, so a new project only needs that one name changed. No hard-coded output paths or city names in file names.
- Example notebook rewritten: short numbered explanations, plots of the year distributions, WSF vs GHSL agreement, change detection, spatial maps and cumulative growth, and a 3D map with topics and rasters. Results are cached in the output `.gpkg` and reused while the footprints are unchanged (`RERUN = True` recomputes).
- `run_pipeline(None, out, aoi=...)` downloads footprints automatically with `footprint_downloaders`.
- New example notebook `examples/san_francisco_panama.ipynb` (3D map via `fancymaps`). EUPL-1.2 license metadata and LICENSE added.
- New `building_year.assign_years()` returning `rs_firstConstructionYear`, `rs_lastModificationYear`, `year` (most recent of both) and `yearSource`. Uses `cadaster_year` (input column or providers registered with `register_cadaster_year_provider`) and runs remote sensing only for the remaining buildings. Rules documented in `building_year.years`.
