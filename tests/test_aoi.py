"""Unit tests for area-of-interest computation from footprints."""

from __future__ import annotations

import geopandas as gpd
from shapely.geometry import Polygon

from building_year.footprints.aoi import compute_area_of_interest


def _square(cx: float, cy: float, half: float) -> Polygon:
    return Polygon(
        [
            (cx - half, cy - half),
            (cx + half, cy - half),
            (cx + half, cy + half),
            (cx - half, cy + half),
        ]
    )


def test_aoi_contains_all_footprints_and_is_buffered():
    footprints = gpd.GeoDataFrame(
        {"building_id": ["a", "b"]},
        geometry=[_square(-84.09, 9.93, 0.0005), _square(-84.07, 9.94, 0.0005)],
        crs="EPSG:4326",
    )
    aoi = compute_area_of_interest(footprints, buffer_m=100.0)

    unbuffered_hull = footprints.union_all().convex_hull
    assert aoi.contains(unbuffered_hull)
    assert aoi.area > unbuffered_hull.area
