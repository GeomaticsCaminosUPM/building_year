"""Interactive folium map generation for building year results.

Submodules:

- :mod:`building_year.maps.colors`: year-to-color scales and legends.
- :mod:`building_year.maps.basemaps`: background tile layer definitions
  (Google Hybrid, Google Satellite, Esri World Imagery, CartoDB Positron).
- :mod:`building_year.maps.controls`: custom Leaflet JS/HTML controls
  (basemap dropdown, opacity slider, year slider) injected into the
  folium layer-control panel.
- :mod:`building_year.maps.builder`: top-level ``build_map`` orchestrator.
- :mod:`building_year.maps.export`: saving the map to HTML.
"""

from building_year.maps.builder import build_map
from building_year.maps.export import save_map

__all__ = ["build_map", "save_map"]
