"""Masking of the downloaded layers and sampling at buildings."""

import geopandas as gpd
import numpy as np
import rasterio
from pyremotesensing.raster import write_geotiff
from rasterio.transform import from_origin
from shapely.geometry import Polygon, box

from building_year.pipeline_urbanization import _sample
from building_year.rasters import products


def test_layer_is_masked_with_the_area_and_reused(tmp_path, monkeypatch):
    source = write_geotiff(tmp_path / "src.tif", np.full((4, 4), 1990, "uint16"), from_origin(0, 4, 1, 1),
                           "EPSG:4326", nodata=0)
    monkeypatch.setattr(products.wsf_evolution, "download", lambda *a, **k: source)
    triangle = Polygon([(0, 0), (4, 0), (0, 4)])
    out = products.download_wsf_evolution(triangle, tmp_path)
    assert out == tmp_path / "wsf" / "wsf_evolution_aoi.tif"
    with rasterio.open(out) as r:
        a = r.read(1)
    assert a[3, 0] == 1990 and a[0, 3] == 0
    monkeypatch.setattr(products.wsf_evolution, "download", None)
    assert products.download_wsf_evolution(triangle, tmp_path) == out


def test_missing_layer_is_not_an_error(tmp_path, monkeypatch):
    def fail(*a, **k):
        raise ValueError("no raster tile covers the area")

    monkeypatch.setattr(products.wsf_evolution, "download", fail)
    monkeypatch.setattr(products.ghsl_built, "download", fail)
    assert products.download_wsf_evolution(box(0, 0, 1, 1), tmp_path) is None
    assert products.download_ghsl_epochs(box(0, 0, 1, 1), tmp_path) == {}


def test_nodata_under_a_building_is_invalid(tmp_path):
    raster = write_geotiff(tmp_path / "a.tif", np.array([[0, 2000]], "uint16"), from_origin(0, 1, 1, 1),
                           "EPSG:4326", nodata=0)
    buildings = gpd.GeoDataFrame(geometry=[box(0.2, 0.2, 0.8, 0.8), box(1.2, 0.2, 1.8, 0.8)], crs="EPSG:4326")
    out = _sample(buildings, raster)
    assert out["valid"].tolist() == [False, True]
    assert np.isnan(out["pixel_value"][0]) and out["pixel_value"][1] == 2000
