"""Unit tests for UTM zone estimation."""

from __future__ import annotations

from shapely.geometry import Point

from building_year.crs import estimate_utm_epsg


def test_northern_hemisphere_zone():
    # San Jose, Costa Rica approx: -84.08, 9.93 -> UTM zone 16N -> EPSG:32616
    assert estimate_utm_epsg(Point(-84.08, 9.93)) == 32616


def test_southern_hemisphere_zone():
    # Santiago, Chile approx: -70.65, -33.45 -> UTM zone 19S -> EPSG:32719
    assert estimate_utm_epsg(Point(-70.65, -33.45)) == 32719


def test_zone_boundaries():
    assert estimate_utm_epsg(Point(-180.0, 10.0)) == 32601
    assert estimate_utm_epsg(Point(179.9, 10.0)) == 32660
