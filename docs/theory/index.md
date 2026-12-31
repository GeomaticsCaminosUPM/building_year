# How it works

Formulas of reflectance, composites, indices and change score are in the
[theory of pyremotesensing](https://geomaticscaminosupm.github.io/pyremotesensing/theory/).
The rules specific to buildings are in [First construction year](../guide/urbanization.md)
and [Change detection](../guide/changes.md). References are in [References](references.md).

## Limitations

1. WSF and GHSL date a 30 m or 100 m pixel. Neighbouring buildings share the year. It is not a cadastral date.
2. The two layers are never merged silently. The consensus column is a diagnostic.
3. Buildings smaller than a pixel mix with their surroundings and are flagged `mixed_pixel_flag`.
4. The change year is a convention on an interval.
5. The type of change is a rule and not a calibrated classifier. Review every demolition.
6. Landsat MSS is excluded.
7. The confidence is a heuristic.

## Data

| Product | Provider |
|---|---|
| WSF Evolution | [DLR](https://geoservice.dlr.de/web/maps/wsf.evolution) |
| GHS-BUILT-S R2023A | [JRC](https://ghsl.jrc.ec.europa.eu/download.php?ds=bu) |
| Landsat Collection 2 Level-2 | [USGS, via Planetary Computer](https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2) |
| Sentinel-2 Level-2A | [Copernicus, via Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) |
