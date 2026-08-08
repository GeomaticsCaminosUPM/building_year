# API keys

No API key is strictly required to run this package — WSF Evolution and
GHSL are downloaded from open DLR/JRC servers, and the Microsoft Planetary
Computer STAC catalog (used for Landsat/Sentinel-2 imagery) is publicly
readable without authentication.

## Optional: Planetary Computer subscription key

Unauthenticated Planetary Computer requests share a low, IP-based rate
limit. If you run the pipeline over many years of imagery (like the San
Jose example, which searches 2000-2023) you may hit `429 Too Many
Requests` errors. Registering for a **free** subscription key raises that
limit substantially.

1. Go to <https://planetarycomputer.microsoft.com/account/request> and
   request access (free, no credit card).
2. Once approved, sign in at
   <https://planetarycomputer.developer.azure-api.net/> and copy your
   subscription key ("Primary key") from your profile page.
3. Create a file named `api_keys.json` at the root of this repository
   (next to `pyproject.toml`):

   ```json
   {
     "planetary_computer": "paste-your-key-here"
   }
   ```

`api_keys.json` is listed in `.gitignore` and will not be committed. If
the file is missing, the pipeline runs anyway, just at the lower
unauthenticated rate limit.

## Background map tiles

The background-map dropdown in the interactive map (`building_year.maps`)
uses public XYZ tile endpoints (Google Hybrid/Satellite, Esri World
Imagery, CartoDB Positron) directly and does not require any API key.
Google's tiles are served through their public `mt1.google.com` endpoint,
which is convenient for development but is subject to Google's terms of
service for any non-development use — review those terms before deploying
this map outside local/research use.
