"""Sentinel-2 Level-2A Surface Reflectance scene search.

Band common names follow the reference methodology exactly: ``red`` and
``green`` use the 10 m bands B04/B03, while ``nir`` deliberately uses the
20 m narrow NIR band **B8A** (not the 10 m wide-NIR B08), because B8A is
spectrally closer to the Landsat NIR band used in the harmonized index
formulas. Mixing up B08 and B8A is one of the explicit error modes flagged
in the reference methodology.
"""

from __future__ import annotations

from datetime import date

import pystac
import pystac_client
from shapely.geometry.base import BaseGeometry
from shapely.geometry import mapping

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

SENTINEL2_COLLECTION = "sentinel-2-l2a"

#: Common-name -> native asset key. NIR intentionally maps to B8A, not B08.
SENTINEL2_BAND_MAP: dict[str, str] = {
    "green": "B03",
    "red": "B04",
    "nir": "B8A",
    "swir1": "B11",
    "swir2": "B12",
    "scl": "SCL",
}


def search_sentinel2_items(
    catalog: pystac_client.Client,
    aoi_geometry_wgs84: BaseGeometry,
    start_year: int,
    end_year: int,
    max_cloud_cover: float = 20.0,
    seasonal_window: tuple[int, int] = (1, 12),
) -> list[pystac.Item]:
    """Search Sentinel-2 Level-2A scenes intersecting the AOI.

    Args:
        catalog: STAC client, see :func:`building_year.imagery.stac_client.open_planetary_computer_catalog`.
        aoi_geometry_wgs84: Area-of-interest polygon in EPSG:4326.
        start_year: First year to search (inclusive).
        end_year: Last year to search (inclusive).
        max_cloud_cover: Maximum acceptable scene cloud cover percentage.
        seasonal_window: ``(start_month, end_month)`` restricting the
            search to a recurring seasonal window in every year.

    Returns:
        A list of STAC items with all required bands, sorted by datetime.
    """
    start_month, end_month = seasonal_window
    date_ranges = [
        f"{year}-{start_month:02d}-01/{year}-{end_month:02d}-28" for year in range(start_year, end_year + 1)
    ]
    items: list[pystac.Item] = []
    for date_range in date_ranges:
        search = catalog.search(
            collections=[SENTINEL2_COLLECTION],
            intersects=mapping(aoi_geometry_wgs84),
            datetime=date_range,
            query={"eo:cloud_cover": {"lt": max_cloud_cover}},
        )
        for item in search.item_collection():
            if not all(band in item.assets for band in SENTINEL2_BAND_MAP.values()):
                continue
            items.append(item)

    items.sort(key=lambda i: i.datetime or date.min)
    logger.info(
        "Found %d usable Sentinel-2 scenes between %d-%d (cloud<%.0f%%)",
        len(items),
        start_year,
        end_year,
        max_cloud_cover,
    )
    return items
