# Columns and files

Columns of remote sensing start with `rs_`. The layer names `wsf_` and `ghsl_` mark their own values.

## Input columns

| Column | Meaning |
|---|---|
| `cadaster_year` or `cadaster_firstConstructionYear` (wins) | construction year from the cadaster |
| `cadaster_lastModificationYear` | optional modification year |
| `survey_year` or `survey_firstConstructionYear` | year from a field survey, used before the cadaster |
| `survey_lastModificationYear` | optional modification year |
| `id` | your building id, kept as `building_id` |

Old names (`cadastre_*`, `*_first_construction_year`, `*_last_modification_year`) are renamed with a warning.

## Result columns

| Column | Meaning |
|---|---|
| `year` | latest construction or modification year of the winning source |
| `yearSource` | `survey`, `cadaster`, `remote_sensing` or `none` |
| `rs_firstConstructionYear` | WSF year, else GHSL epoch. Empty where a survey or cadaster year decided |
| `rs_lastModificationYear` | detected change year when later than the first construction |

## Diagnostics

| Column | Meaning |
|---|---|
| `wsf_firstConstructionYear`, `wsf_valid`, `wsf_samplingMethod` | WSF year and how it was read |
| `ghsl_firstConstructionYear`, `ghsl_firstPeriod`, `ghsl_valid`, `ghsl_samplingMethod` | first built GHSL epoch, its period and how it was read |
| `rs_firstConstructionDifference`, `rs_constructionDateAgreement`, `rs_firstConstructionConsensus` | [comparison of both](urbanization.md#comparison) |
| `rs_changeDetected` | a persistent change was found |
| `rs_changeYear`, `rs_changeYears` | selected year and all candidate years |
| `rs_changeYearStatus`, `rs_changeConfidence`, `rs_changeTypeProbable` | [change detection](changes.md) |
| `rs_changeIntervalStart`, `rs_changeIntervalEnd`, `rs_changeYearUncertainty` | interval of the change and its width |
| `rs_changedPixelFraction` | share of the footprint pixels that changed |

## Files

| File | Content |
|---|---|
| `buildings_first_construction_changes.gpkg`, `buildings_results.csv` | all columns |
| `year_raster.tif` | 30 m raster over the whole area with the latest construction or modification year, 0 for no settlement |
| `interactive_map.html` | [map](map.md) |
| `cache/` | cropped rasters |
