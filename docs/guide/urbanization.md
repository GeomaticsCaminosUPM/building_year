# First construction year

`estimate_first_urbanization(footprints, area, cache_dir)` adds the columns of both layers.
The layers are downloaded by [pyCensus](https://github.com/CityScope/pyCensus) and cropped to the area.

| Layer | Pixel | Years | Value |
|---|---|---|---|
| [WSF Evolution](https://geoservice.dlr.de/web/maps/wsf.evolution) (DLR) | 30 m | 1985 to 2015 | year the pixel was first seen as settlement, 0 for none |
| [GHS-BUILT-S R2023A](https://ghsl.jrc.ec.europa.eu/download.php?ds=bu) (JRC) | 100 m, Mollweide | every 5 years from 1975 to 2020 | built surface in m2 |

The area is the convex hull of the footprints widened by `buffer_m` (300 m).

## Sampling

The centroid of each building is read. If it is outside the polygon (ring shaped buildings) or has no data,
a point inside the polygon is read instead.

## GHSL rule

A pixel is built when more than 10 % of its area is built surface (1,000 m2 in a 100 m pixel).
The first epoch above the threshold is `ghsl_firstConstructionYear` and `ghsl_firstPeriod` is its 5 year interval.
Later epochs are not checked for persistence. Epochs after 2020 are projections and are not used.

## Comparison

Both years stay in their own columns.

| `rs_constructionDateAgreement` | Difference |
|---|---|
| `strong` | 5 years or less |
| `moderate` | 6 to 10 years |
| `weak` | more than 10 years |
| `unavailable` | one is missing |

`rs_firstConstructionConsensus` is the earlier year when the agreement is strong or moderate.
`rs_firstConstructionYear` is the WSF year, or the GHSL year when WSF has none.
