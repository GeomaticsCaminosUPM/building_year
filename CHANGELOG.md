# Changelog

## Unreleased

- Field survey years: `survey_year` (or `survey_first_construction_year`) and `survey_last_modification_year` rank between the cadaster and remote sensing (`year_source = "survey"`, no remote sensing for those buildings); `cadaster_first_construction_year` is read and wins over `cadaster_year`.

- New documentation page *Naming conventions* (`docs/naming.rst`): input columns, final year columns, per-source and change-detection columns.

- Example notebook: the first code cell after the install defines `OUTPUT = Path("output")` and every file the notebook writes (`work/`, `cache/`, `years.gpkg`, `years_map.html`) goes below it, so a new project only needs that one name changed. No hard-coded output paths or city names in file names.
- Example notebook rewritten: short numbered explanations, plots of the year distributions, WSF vs GHSL agreement, change detection, spatial maps and cumulative growth, and a 3D map with topics and rasters. Results are cached in the output `.gpkg` and reused while the footprints are unchanged (`RERUN = True` recomputes).
- `run_pipeline(None, out, aoi=...)` downloads footprints automatically with `footprint_downloaders`.
- New example notebook `examples/san_francisco_panama.ipynb` (3D map via `fancymaps`); EUPL-1.2 license metadata and LICENSE added.
- New `building_year.assign_years()` returning `first_construction_year`, `last_modification_year`, `year` (most recent of both) and `year_source`. Uses `cadaster_year` (input column or providers registered with `register_cadaster_year_provider`) and runs remote sensing only for the remaining buildings. Rules documented in `building_year.years`.
