"""Landsat Collection 2 Level-2 Surface Reflectance scene search.

Only Landsat sensors that carry all five bands required by the spectral
indices in :mod:`building_year.indices.formulas` (green, red, NIR, SWIR1,
SWIR2) are usable: Landsat 4/5 Thematic Mapper, Landsat 7 ETM+, and Landsat
8/9 OLI. Landsat 1-3/4-5 MSS is explicitly excluded because it lacks the
SWIR bands. Band common names are harmonized here so downstream code never
has to branch on sensor identity.
"""

from __future__ import annotations

from datetime import date

import pystac
import pystac_client
from shapely.geometry.base import BaseGeometry
from shapely.geometry import mapping

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

LANDSAT_COLLECTION = "landsat-c2-l2"

#: Common-name -> native asset key, identical across TM/ETM+/OLI in the
#: Planetary Computer Collection-2 Level-2 product.
LANDSAT_BAND_MAP: dict[str, str] = {
    "green": "green",
    "red": "red",
    "nir": "nir08",
    "swir1": "swir16",
    "swir2": "swir22",
    "qa_pixel": "qa_pixel",
}

#: Sensors excluded because they lack SWIR bands required by the indices.
_EXCLUDED_PLATFORMS = {"landsat-1", "landsat-2", "landsat-3"}


def search_landsat_items(
    catalog: pystac_client.Client,
    aoi_geometry_wgs84: BaseGeometry,
    start_year: int,
    end_year: int,
    max_cloud_cover: float = 30.0,
    seasonal_window: tuple[int, int] = (1, 12),
) -> list[pystac.Item]:
    """Search Landsat Collection 2 Level-2 scenes intersecting the AOI.

    Args:
        catalog: STAC client, see :func:`building_year.imagery.stac_client.open_planetary_computer_catalog`.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        start_year: First year to search (inclusive).
        end_year: Last year to search (inclusive).
        max_cloud_cover: Maximum acceptable scene cloud cover percentage.
        seasonal_window: ``(start_month, end_month)`` restricting the
            search to a recurring seasonal window in every year.

    Returns:
        A list of STAC items with all required bands, sorted by datetime,
        excluding MSS-only platforms.
    """
    start_month, end_month = seasonal_window
    date_ranges = [
        f"{year}-{start_month:02d}-01/{year}-{end_month:02d}-28" for year in range(start_year, end_year + 1)
    ]
    items: list[pystac.Item] = []
    for date_range in date_ranges:
        search = catalog.search(
            collections=[LANDSAT_COLLECTION],
            intersects=mapping(aoi_geometry_wgs84),
            datetime=date_range,
            query={"eo:cloud_cover": {"lt": max_cloud_cover}},
        )
        for item in search.item_collection():
            platform = str(item.properties.get("platform", "")).lower()
            if any(excluded in platform for excluded in _EXCLUDED_PLATFORMS):
                continue
            if not all(band in item.assets for band in LANDSAT_BAND_MAP.values()):
                continue
            items.append(item)

    items.sort(key=lambda i: i.datetime or date.min)
    logger.info(
        "Found %d usable Landsat scenes between %d-%d (cloud<%.0f%%)",
        len(items),
        start_year,
        end_year,
        max_cloud_cover,
    )
    return items
