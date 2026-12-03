"""Combined first-construction / last-modification year raster."""

import numpy as np
import rasterio
import xarray as xr
from rasterio.transform import from_origin

from building_year.rasters.year_raster import combine_years, write_last_change_raster, year_raster


def _tif(path, arr, res=30.0, crs="EPSG:32617"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                       dtype="float32", crs=crs, transform=from_origin(500000, 1000000, res, res), nodata=0) as d:
        d.write(arr.astype("float32"), 1)


def test_combine_takes_the_latest_year_only_on_built_pixels():
    first = np.array([[1990, 0], [2000, 1985]])
    last = np.array([[2010, 2012], [1995, 0]])
    out = combine_years(first, last)
    assert out.tolist() == [[2010, 0], [2000, 1985]]  # no first year -> nothing; earlier change ignored


def test_year_raster_from_cached_products(tmp_path):
    wsf = np.zeros((4, 4)); wsf[0, :2] = 1990; wsf[3, 3] = 2005
    _tif(tmp_path / "wsf" / "wsf_evolution_aoi.tif", wsf)
    last = np.zeros((4, 4)); last[0, 0] = 2018; last[3, 3] = 1999
    _tif(tmp_path / "changes" / "last_change_year.tif", last)
    out = year_raster(tmp_path)
    with rasterio.open(out) as r:
        a = r.read(1)
    assert a[0, 0] == 2018 and a[0, 1] == 1990 and a[3, 3] == 2005 and a[2, 2] == 0


def test_write_last_change_raster_keeps_the_latest_flag(tmp_path):
    x, y = np.arange(3) * 30.0 + 500015, np.arange(3)[::-1] * 30.0 + 999915
    da = xr.DataArray(np.zeros((3, 3)), coords={"y": y, "x": x}, dims=("y", "x"))
    f1 = np.zeros((3, 3), bool); f1[0, 0] = True
    f2 = np.zeros((3, 3), bool); f2[0, 0] = True; f2[1, 1] = True
    p = write_last_change_raster({2005: (f1, da), 2010: (f2, da)}, tmp_path / "c.tif", 32617)
    with rasterio.open(p) as r:
        a = r.read(1)
    assert a[0, 0] == 2010 and a[1, 1] == 2010 and a[2, 2] == 0
