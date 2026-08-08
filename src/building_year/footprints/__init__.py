"""Building footprint loading and area-of-interest utilities."""

from building_year.footprints.aoi import compute_area_of_interest
from building_year.footprints.loader import load_building_footprints

__all__ = ["load_building_footprints", "compute_area_of_interest"]
