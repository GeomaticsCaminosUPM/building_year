"""Unit tests for year-to-color mapping used in the folium map."""

from __future__ import annotations

import math

from building_year.maps.colors import NO_DATA_COLOR, build_year_color_lookup, year_to_hex_color


def test_none_year_returns_no_data_color():
    assert year_to_hex_color(None, 1990, 2020) == NO_DATA_COLOR
    assert year_to_hex_color(float("nan"), 1990, 2020) == NO_DATA_COLOR


def test_min_and_max_year_are_distinct_colors():
    low = year_to_hex_color(1990, 1990, 2020)
    high = year_to_hex_color(2020, 1990, 2020)
    assert low != high
    assert low.startswith("#") and len(low) == 7


def test_build_year_color_lookup_handles_missing_values():
    colors, min_year, max_year = build_year_color_lookup([1990, None, 2020, math.nan])
    assert colors[1] == NO_DATA_COLOR
    assert colors[3] == NO_DATA_COLOR
    assert min_year == 1990
    assert max_year == 2020
