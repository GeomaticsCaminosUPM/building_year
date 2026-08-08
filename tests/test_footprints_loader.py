"""Unit tests for building footprint loading and repair."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
from shapely.geometry import Polygon

from building_year.footprints.loader import load_building_footprints


def test_load_generates_stable_ids_and_repairs_geometry(tmp_path: Path):
    # A self-intersecting "bowtie" polygon, classic invalid geometry.
    bowtie = Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])
    valid_square = Polygon([(2, 0), (3, 0), (3, 1), (2, 1)])

    gdf = gpd.GeoDataFrame({"name": ["bowtie", "square"]}, geometry=[bowtie, valid_square], crs="EPSG:4326")
    path = tmp_path / "test_footprints.gpkg"
    gdf.to_file(path, driver="GPKG")

    loaded = load_building_footprints(path)

    assert len(loaded) == 2
    assert loaded["building_id"].is_unique
    assert loaded.geometry.is_valid.all()
    assert str(loaded.crs) == "EPSG:4326"


def test_load_reuses_existing_unique_id_field(tmp_path: Path):
    square = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    gdf = gpd.GeoDataFrame({"my_id": ["X1", "X2"]}, geometry=[square, square], crs="EPSG:4326")
    path = tmp_path / "ids.gpkg"
    gdf.to_file(path, driver="GPKG")

    loaded = load_building_footprints(path, id_field="my_id")
    assert list(loaded["building_id"]) == ["X1", "X2"]
