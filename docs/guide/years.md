# Final year and code quality

## One year per building

`assign_years()` writes `rs_firstConstructionYear`, `rs_lastModificationYear`, `year` and `yearSource`.

| Order | Source | Columns | `yearSource` |
|---|---|---|---|
| 1 | field survey | `survey_year` or `survey_firstConstructionYear`, `survey_lastModificationYear` | `survey` |
| 2 | cadaster | `cadaster_year` or `cadaster_firstConstructionYear` (wins), `cadaster_lastModificationYear`, or a provider registered with `register_cadaster_year_provider` | `cadaster` |
| 3 | satellite | WSF Evolution, else GHSL. A later `rs_changeYear` is the last modification | `remote_sensing` |

Buildings with a survey or cadaster year are not sent to remote sensing.
`year` is the latest of the construction and the modification year. Years before 1000 or in the future are ignored.

## Code quality

`building_year.code_quality` turns `year` into `codeQuality`, one of `pre-code`, `low-code`, `medium-code`
and `high-code`. A table says from which year each category starts. Earlier buildings are `pre-code`.

| Country | low-code | moderate (medium-code) | high-code |
|---|---|---|---|
| Costa Rica | 1974 | 1986 | 2003 |
| Dominican Republic | 1979 | 2011 | |
| Guatemala | 1996 | | |

Other countries have no table and `codeQuality` stays empty. No year is guessed.
Own tables win over the defaults. They are a dict, a dict per country or a JSON file.

```python
from building_year.code_quality import code_quality_column

own = {"low-code": 1970, "medium-code": 1990, "high-code": 2010}
gdf["codeQuality"] = code_quality_column(gdf["year"], country="panama", code_years=own)
```
