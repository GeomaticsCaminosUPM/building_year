"""Unit test for vectorized per-building change-score aggregation."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import xarray as xr
from shapely.geometry import box

from building_year.changes.aggregate import aggregate_change_score_per_building


def test_aggregate_matches_expected_per_building_stats():
    # 4x4 grid, 10 m pixels, building A covers the left 2 columns (8 pixels),
    # building B covers the right 2 columns. All pixels valid.
    x_coords = np.array([5.0, 15.0, 25.0, 35.0])
    y_coords = np.array([35.0, 25.0, 15.0, 5.0])  # north-up, descending

    score = np.array(
        [
            [1.0, 1.0, 5.0, 5.0],
            [1.0, 1.0, 5.0, 5.0],
            [2.0, 2.0, 6.0, 6.0],
            [2.0, 2.0, 6.0, 6.0],
        ]
    )
    change_flag = score > 4.0
    support = np.where(change_flag, 2, 0)

    change_score = xr.Dataset(
        {
            "combined_score": (("y", "x"), score),
            "change_flag": (("y", "x"), change_flag),
            "supporting_index_count": (("y", "x"), support),
        },
        coords={"x": x_coords, "y": y_coords},
    )

    footprints = gpd.GeoDataFrame(
        {"building_id": ["A", "B"]},
        geometry=[box(0, 0, 20, 40), box(20, 0, 40, 40)],
        crs="EPSG:32616",
    )

    result = aggregate_change_score_per_building(footprints, change_score, raster_crs_epsg=32616, pixel_size_m=10.0)

    assert result.loc[0, "valid_pixel_count"] == 8
    assert result.loc[0, "changed_pixel_count"] == 0
    assert result.loc[0, "mean_change_score"] == 1.5

    assert result.loc[1, "valid_pixel_count"] == 8
    assert result.loc[1, "changed_pixel_count"] == 8
    assert result.loc[1, "mean_change_score"] == 5.5
    assert result.loc[1, "supporting_index_count"] == 2
