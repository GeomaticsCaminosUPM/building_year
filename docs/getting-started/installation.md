# Installation

Python 3.11.5 or newer.

```bash
pip install "building-year @ git+https://github.com/GeomaticsCaminosUPM/building_year.git"
```

| Extra | For |
|---|---|
| `viz` | the maps and notebook tools of the example |

Installed with it: [pyremotesensing](https://github.com/GeomaticsCaminosUPM/pyremotesensing) (imagery)
[pygeofeatures](https://github.com/CityScope/pyGeoFeatures) (footprints) and [pyCensus](https://github.com/CityScope/pyCensus) (settlement layers).

## Keys

No key is needed. WSF Evolution and GHSL are open downloads and the Planetary Computer is readable without one.

Without a key the Planetary Computer limits requests by IP and long series may answer `429 Too Many Requests`.
A free subscription key raises the limit.

1. Ask for access at <https://planetarycomputer.microsoft.com/account/request>.
2. Copy the primary key from your profile at <https://planetarycomputer.developer.azure-api.net/>.
3. Set it before running.

```bash
export PC_SDK_SUBSCRIPTION_KEY=your-key
```

The background tiles of the map need no key. Their terms apply, in particular those of Google for any use
beyond development.
