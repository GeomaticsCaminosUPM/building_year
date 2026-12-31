"""Combined first-construction / last-modification year raster."""

import numpy as np
import rasterio
from rasterio.transform import from_origin

from building_year.rasters.year_raster import combine_years, year_raster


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
