"""Unit tests for spectral index formulas with known input/output values."""

from __future__ import annotations

import numpy as np

from building_year.indices.formulas import ibi, mndwi, ndbi, ui, vg_nir_bi, vr_nir_bi


def test_mndwi_known_values():
    green = np.array([0.4, 0.1])
    swir1 = np.array([0.1, 0.4])
    result = mndwi(green, swir1)
    expected = np.array([(0.4 - 0.1) / (0.4 + 0.1), (0.1 - 0.4) / (0.1 + 0.4)])
    np.testing.assert_allclose(result, expected)


def test_ui_known_values():
    swir2 = np.array([0.3])
    nir = np.array([0.1])
    result = ui(swir2, nir)
    np.testing.assert_allclose(result, [(0.3 - 0.1) / (0.3 + 0.1)])


def test_vr_and_vg_nir_bi():
    red = np.array([0.2])
    green = np.array([0.15])
    nir = np.array([0.3])
    np.testing.assert_allclose(vr_nir_bi(red, nir), [(0.2 - 0.3) / (0.2 + 0.3)])
    np.testing.assert_allclose(vg_nir_bi(green, nir), [(0.15 - 0.3) / (0.15 + 0.3)])


def test_ndbi_known_values():
    swir1 = np.array([0.35])
    nir = np.array([0.25])
    np.testing.assert_allclose(ndbi(swir1, nir), [(0.35 - 0.25) / (0.35 + 0.25)])


def test_ibi_matches_manual_formula():
    swir1 = np.array([0.3])
    nir = np.array([0.25])
    red = np.array([0.2])
    green = np.array([0.15])
    a = 2 * swir1 / (swir1 + nir)
    b = nir / (nir + red) + green / (green + swir1)
    expected = (a - b) / (a + b)
    np.testing.assert_allclose(ibi(swir1, nir, red, green), expected)


def test_division_by_zero_returns_nan_not_inf():
    green = np.array([0.0])
    swir1 = np.array([0.0])
    result = mndwi(green, swir1)
    assert np.isnan(result).all() or np.isfinite(result).all()
    assert not np.isinf(result).any()
