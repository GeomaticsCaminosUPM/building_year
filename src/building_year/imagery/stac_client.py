"""Connection to the Microsoft Planetary Computer STAC catalog.

STAC (SpatioTemporal Asset Catalog) is used instead of bulk downloads so
that only the Landsat and Sentinel-2 scenes intersecting the area of
interest and the requested date ranges are ever transferred. Planetary
Computer requires signing asset URLs with a short-lived SAS token before
they can be read by GDAL/rasterio; :func:`open_planetary_computer_catalog`
wires the ``planetary_computer`` signing hook into ``pystac_client`` so
every search result returned downstream already has usable asset URLs.
"""

from __future__ import annotations

import planetary_computer
import pystac_client

from building_year.api_keys import configure_planetary_computer_key
from building_year.logging_utils import get_logger

logger = get_logger(__name__)

PLANETARY_COMPUTER_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"


def open_planetary_computer_catalog() -> pystac_client.Client:
    """Open a signed connection to the Planetary Computer STAC API.

    If ``api_keys.json`` provides a ``"planetary_computer"`` subscription
    key (see ``API_KEYS.md``), it is applied to raise the API rate limit
    above the low unauthenticated default; otherwise the catalog is used
    anonymously.

    Returns:
        A :class:`pystac_client.Client` configured to automatically sign
        asset hrefs with a Planetary Computer SAS token on every search.
    """
    if not configure_planetary_computer_key():
        logger.info("No Planetary Computer API key configured; using unauthenticated rate limit")
    logger.info("Connecting to Planetary Computer STAC catalog")
    return pystac_client.Client.open(
        PLANETARY_COMPUTER_STAC_URL,
        modifier=planetary_computer.sign_inplace,
    )
