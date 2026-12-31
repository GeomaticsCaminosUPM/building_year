"""Change detection on synthetic yearly composites."""

import geopandas as gpd
import numpy as np
import xarray as xr
from pystac_client.exceptions import APIError
from shapely.geometry import box

from building_year import pipeline_changes


def _composite(built: bool):
    rng = np.random.default_rng(1)
    x, y = 500015.0 + 30 * np.arange(20), 999985.0 - 30 * np.arange(20)
    values = {"green": 0.1, "red": 0.08, "nir": 0.4, "swir1": 0.2, "swir2": 0.1}
    data = {}
    for name, value in values.items():
        image = value + rng.normal(0, 0.001, (20, 20))
        if built:
            image[5:9, 5:9] = {"nir": 0.2, "swir2": 0.35}.get(name, value)
        data[name] = (("y", "x"), image.astype("float32"))
    return xr.Dataset(data, coords={"x": x, "y": y})


def test_a_built_block_gets_its_change_year(tmp_path, monkeypatch):
    composites = {year: _composite(year >= 2003) for year in range(2000, 2007)}
    monkeypatch.setattr(pipeline_changes, "open_catalog", lambda: None)
    monkeypatch.setattr(pipeline_changes, "_composites",
                        lambda catalog, sensor, *a: composites if sensor.name == "landsat" else {})
    footprints = gpd.GeoDataFrame(
        {"building_id": ["changed", "same"]},
        geometry=[box(500150, 999730, 500270, 999850), box(500450, 999430, 500540, 999520)], crs="EPSG:32617",
    ).to_crs(4326)
    out = pipeline_changes.detect_changes(footprints, footprints.union_all().convex_hull, tmp_path,
                                          minimum_persistent_years=1, change_raster_path=tmp_path / "c.tif")
    assert out["rs_changeDetected"].tolist() == [True, False]
    assert out["rs_changeYear"].iloc[0] == 2003
    assert (tmp_path / "c.tif").exists()


def test_changes_are_unknown_when_the_image_server_does_not_answer(tmp_path, monkeypatch):
    def down():
        raise APIError("504")

    monkeypatch.setattr(pipeline_changes, "open_catalog", down)
    footprints = gpd.GeoDataFrame({"building_id": ["a"]}, geometry=[box(-79.51, 8.99, -79.509, 8.991)], crs=4326)
    out = pipeline_changes.detect_changes(footprints, footprints.union_all(), tmp_path)
    assert out["rs_changeYearStatus"].tolist() == ["no_imagery"]
    assert out["rs_changeDetected"].isna().all() and out["rs_changeYear"].isna().all()
