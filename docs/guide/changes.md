# Change detection

`detect_changes(footprints, area, cache_dir)` adds the change columns.
Imagery, masks, composites, indices and scores are those of
[pyremotesensing](https://geomaticscaminosupm.github.io/pyremotesensing/theory/).

| Step | Here |
|---|---|
| Sensors | Landsat 4, 5, 7, 8 and 9 (cloud cover up to 30 %) and Sentinel-2 L2A (up to 20 %, near infrared B8A). Landsat MSS has no shortwave infrared and is not used |
| Composites | yearly median on the Landsat grid (30 m), at least 2 clear observations. Years without them are dropped and not filled |
| Years with both sensors | the Landsat composite is used, Sentinel-2 fills the other years |
| Indices | MNDWI, UI, VrNIR-BI, VgNIR-BI, clipped to -1 to 1 |
| Score | robust standardized differences of consecutive years, change flag with 2 supporting indices or one strong one |
| Per building | pixels touched by the footprint. `rs_changedPixelFraction` and the 95th percentile of the score |
| Year | largest persistent break of the score (at least 10 % of pixels changed, 2 following intervals, smoothing over 3) |

## Year of change

`rs_changeYear` is the end of the selected interval. It is a convention and not an exact date.

| `rs_changeYearStatus` | Meaning |
|---|---|
| `resolved` | a persistent break was found |
| `no_change` | no interval changed enough |
| `interval_only` | fewer than two usable years, no year is given |
| `no_imagery` | the image server did not answer, changes are unknown |

`rs_changeConfidence` is \(m / (m + 3)\) with \(m\) the smoothed score. It is not a probability.

## Type of change

Rules on the urban index (UI) before and after the selected break.
The built threshold is 0 and a significant change of UI is 0.08.

| `rs_changeTypeProbable` | Rule |
|---|---|
| `insufficient_data` | no valid pixel or unknown detection |
| `no_change` | no change detected |
| `new_construction` | UI rises from 0 or below to above 0 |
| `demolition` | UI falls from above 0 to 0 or below |
| `rehabilitation` | UI stays above 0 with at least 2 supporting indices |
| `indeterminate` | UI missing, difference below 0.08 or any other case |

A `demolition` is a flag to review. Footprint layers seldom hold demolished buildings, so it may be an old
footprint, a rebuilding, a shadow or a registration error.
