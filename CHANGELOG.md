# Changelog

## Unreleased

- Example notebook rewritten: short numbered explanations, plots of the year distributions, WSF vs GHSL agreement, change detection, spatial maps and cumulative growth, and a 3D map with topics and rasters. Results are cached in the output `.gpkg` and reused while the footprints are unchanged (`RERUN = True` recomputes).
- `run_pipeline(None, out, aoi=...)` downloads footprints automatically with `footprint_downloaders`.
- New example notebook `examples/san_francisco_panama.ipynb` (3D map via `fancymaps`); EUPL-1.2 license metadata and LICENSE added.
- New `building_year.assign_years()` returning `first_construction_year`, `last_modification_year`, `year` (most recent of both) and `year_source`. Uses `cadaster_year` (input column or providers registered with `register_cadaster_year_provider`) and runs remote sensing only for the remaining buildings. Rules documented in `building_year.years`.
