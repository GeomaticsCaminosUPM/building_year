"""Background basemap tile layer definitions.

Defines the set of background imagery/street sources the user can pick
from in the map's basemap dropdown: Google Hybrid, Google Satellite, Esri
World Imagery satellite, and CartoDB Positron. Google Maps tiles are
accessed through their documented ``mt{s}.google.com`` XYZ endpoint, which
is a common pattern for embedding Google basemaps outside the official
Google Maps JavaScript API; using it in a deployed application is subject
to Google's terms of service, which the calling project is responsible for
reviewing before non-development use.

The street-map option deliberately points at CartoDB's ``basemaps.
cartocdn.com`` endpoint rather than ``tile.openstreetmap.org`` directly:
OSM's own tile server is a volunteer-funded resource with a strict usage
policy that explicitly discourages embedding it in third-party
applications/products (only lightweight, low-volume, browser-only use is
tolerated, and heavy or automated use can get an IP banned). CartoDB
Positron renders the same underlying OpenStreetMap data but is a CDN
explicitly operated for this kind of direct embedding, with attribution to
both CARTO and OpenStreetMap contributors as required.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BasemapDefinition:
    """A single selectable background tile source.

    Attributes:
        key: Stable identifier used in the dropdown ``<option value=...>``.
        label: Human-readable label shown in the dropdown.
        tile_url: XYZ tile URL template.
        attribution: Attribution string required by the tile provider.
        max_zoom: Maximum zoom level supported by the source.
    """

    key: str
    label: str
    tile_url: str
    attribution: str
    max_zoom: int = 20


BASEMAPS: tuple[BasemapDefinition, ...] = (
    BasemapDefinition(
        key="google_hybrid",
        label="Google Hybrid",
        tile_url="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}",
        attribution="Imagery &copy; Google",
    ),
    BasemapDefinition(
        key="google_satellite",
        label="Google Satellite",
        tile_url="https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}",
        attribution="Imagery &copy; Google",
    ),
    BasemapDefinition(
        key="esri_world_imagery",
        label="Esri World Imagery",
        tile_url=(
            "https://server.arcgisonline.com/ArcGIS/rest/services/"
            "World_Imagery/MapServer/tile/{z}/{y}/{x}"
        ),
        attribution="Esri, Maxar, Earthstar Geographics, and the GIS community",
    ),
    BasemapDefinition(
        key="cartodb_positron",
        label="CartoDB Positron (streets)",
        tile_url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        attribution=(
            "&copy; OpenStreetMap contributors &copy; "
            '<a href="https://carto.com/attributions">CARTO</a>'
        ),
        max_zoom=19,
    ),
)


def get_basemap(key: str) -> BasemapDefinition:
    """Look up a basemap definition by its key.

    Args:
        key: One of the ``key`` values in :data:`BASEMAPS`.

    Returns:
        The matching :class:`BasemapDefinition`.

    Raises:
        KeyError: If no basemap with that key is defined.
    """
    for basemap in BASEMAPS:
        if basemap.key == key:
            return basemap
    raise KeyError(f"Unknown basemap key: {key}")
