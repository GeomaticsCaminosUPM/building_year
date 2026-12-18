"""Sentinel-2 L2A DN to reflectance, before and after processing baseline 04.00."""

import datetime

import numpy as np
import xarray as xr
from building_year.imagery.composites import (
    sentinel2_boa_offset,
    sentinel2_dn_to_reflectance,
)


def test_offset_from_baseline():
    assert sentinel2_boa_offset("03.00") == 0.0
    assert sentinel2_boa_offset("04.00") == -1000.0
    assert sentinel2_boa_offset("05.10") == -1000.0


def test_offset_from_date_without_baseline():
    assert sentinel2_boa_offset(None, datetime.date(2021, 12, 31)) == 0.0
    assert sentinel2_boa_offset(None, datetime.date(2022, 1, 25)) == -1000.0
    assert sentinel2_boa_offset(None) == 0.0


def test_dn_to_reflectance_pre_and_post_baseline():
    dn = xr.DataArray(
        np.array([[3000, 0], [3000, 0]], dtype="uint16"),
        dims=("time", "x"),
        coords={"time": [0, 1]},
    )
    offsets = xr.DataArray([0.0, -1000.0], dims="time", coords={"time": [0, 1]})
    out = sentinel2_dn_to_reflectance(dn, offsets)
    assert np.isclose(out.values[0, 0], 0.3)
    assert np.isclose(out.values[1, 0], 0.2)
    assert np.isnan(out.values[:, 1]).all()


def test_same_reflectance_gives_same_value_across_baselines():
    pre = sentinel2_dn_to_reflectance(xr.DataArray(np.array([2500.0])), 0.0)
    post = sentinel2_dn_to_reflectance(xr.DataArray(np.array([3500.0])), -1000.0)
    assert np.allclose(pre, post)
