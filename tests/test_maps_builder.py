"""Smoke test for building the interactive map from synthetic data.

Does not touch the network: builds a tiny synthetic GeoDataFrame with the
columns the map builder expects and checks that the resulting HTML
contains the expected interactive controls (basemap dropdown, opacity
slider, year slider, and both color-mode layers).
"""

from __future__ import annotations

import geopandas as gpd
from shapely.geometry import Polygon

from building_year.maps.builder import build_map
from building_year.maps.colors import NO_DATA_COLOR, year_to_hex_color


def _square(cx: float, cy: float, half: float) -> Polygon:
    return Polygon(
        [
            (cx - half, cy - half),
            (cx + half, cy - half),
            (cx + half, cy + half),
            (cx - half, cy + half),
        ]
    )


def _synthetic_footprints() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "building_id": ["b1", "b2", "b3"],
            "rs_firstConstructionYear": [1995, 2005, None],
            "rs_changeYear": [2010, None, 2015],
            "rs_changeYears": [[2010], [], [2015, 2016]],
        },
        geometry=[
            _square(-84.09, 9.93, 0.0005),
            _square(-84.089, 9.931, 0.0005),
            _square(-84.088, 9.932, 0.0005),
        ],
        crs="EPSG:4326",
    )


def test_build_map_contains_expected_controls():
    footprints = _synthetic_footprints()
    fmap = build_map(footprints, mode="both")
    html = fmap.get_root().render()

    assert "Color by: first urbanization year" in html
    assert "Color by: last change year" in html
    assert "Background map" in html
    assert "Background opacity" in html
    assert "Change year" in html
    assert "Google Hybrid" in html
    assert "Google Satellite" in html
    assert "CartoDB" in html
    assert "tile.openstreetmap.org" not in html


def test_build_map_single_mode_only_adds_one_layer():
    footprints = _synthetic_footprints()
    fmap = build_map(footprints, mode="first_urbanization")
    html = fmap.get_root().render()

    assert "Color by: first urbanization year" in html
    assert "Color by: last change year" not in html


def test_build_map_always_shows_legend():
    footprints = _synthetic_footprints()
    fmap = build_map(footprints, mode="both")
    html = fmap.get_root().render()

    assert "building-year-legend" in html
    assert "First urbanization year" in html
    assert "No data" in html


def test_build_map_change_legend_falls_back_when_no_change_data():
    footprints = _synthetic_footprints()
    footprints["rs_changeYear"] = [None, None, None]
    footprints["rs_changeYears"] = [[], [], []]

    fmap = build_map(footprints, mode="both")
    html = fmap.get_root().render()

    assert "no change data" in html.lower()
    # The change-mode legend domain should match the first-urbanization one
    # (1995-2005 in the synthetic fixture) instead of the sentinel 0-1 range
    # used when a color scale has no valid values at all.
    assert '"Last change year", 1995.0, 2005.0' in html


def test_no_change_building_falls_back_to_first_urbanization_color():
    """A building with a real change year elsewhere in the dataset, but no
    change of its own, should be colored by its first-urbanization year in
    "last change year" mode rather than the flat no-data grey."""
    footprints = _synthetic_footprints()
    # b1: change_year=2010 (real). b2: change_year=None, first=2005 (should
    # fall back). b3: change_year=2015 (real), first=None (no fallback data
    # available either, stays no-data grey).
    fmap = build_map(footprints, mode="both")
    html = fmap.get_root().render()

    # Real change years use the change-year domain (2010-2015 here).
    b1_change_color = year_to_hex_color(2010, 2010, 2015)
    b3_change_color = year_to_hex_color(2015, 2010, 2015)
    assert f'"fill_color_change": "{b1_change_color}"' in html
    assert f'"fill_color_change": "{b3_change_color}"' in html

    # b2 has no change year: falls back to its first-urbanization color
    # (domain 1995-2005 from the fixture), not the change-year domain and
    # not the flat no-data grey.
    b2_fallback_color = year_to_hex_color(2005, 1995, 2005)
    assert f'"fill_color_change": "{b2_fallback_color}"' in html
    assert b2_fallback_color != NO_DATA_COLOR

    # b3 has neither a first-urbanization year, so it stays no-data grey
    # for the first-urbanization property (but keeps its real change color).
    assert f'"fill_color_first_urbanization": "{NO_DATA_COLOR}"' in html
