"""Satellite imagery acquisition (Landsat / Sentinel-2) via STAC."""

from building_year.imagery.composites import build_annual_composites
from building_year.imagery.landsat import search_landsat_items
from building_year.imagery.sentinel2 import search_sentinel2_items
from building_year.imagery.stac_client import open_planetary_computer_catalog

__all__ = [
    "open_planetary_computer_catalog",
    "search_landsat_items",
    "search_sentinel2_items",
    "build_annual_composites",
]
