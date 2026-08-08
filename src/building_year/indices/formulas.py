"""Pure spectral index formulas, shared by Landsat and Sentinel-2.

Every index is a normalized-difference-style ratio of two harmonized
common-name bands (``green``, ``red``, ``nir``, ``swir1``, ``swir2``):

- ``MNDWI`` (Modified Normalized Difference Water Index):
  ``(green - swir1) / (green + swir1)``. High values indicate open water,
  used to exclude water from built-up change candidates.
- ``UI`` (Urban Index): ``(swir2 - nir) / (swir2 + nir)``. Higher values
  indicate impervious/built-up surfaces.
- ``VrNIR_BI`` (Visible red - NIR Built-up Index):
  ``(red - nir) / (red + nir)``.
- ``VgNIR_BI`` (Visible green - NIR Built-up Index):
  ``(green - nir) / (green + nir)``.
- ``NDBI`` (optional, Normalized Difference Built-up Index):
  ``(swir1 - nir) / (swir1 + nir)``.
- ``IBI`` (optional, Index-based Built-up Index): a composite of NDBI-like,
  SAVI-like and MNDWI-like terms,
  ``IBI = (A - B) / (A + B)`` with
  ``A = 2 * swir1 / (swir1 + nir)`` and
  ``B = nir / (nir + red) + green / (green + swir1)``.

All formulas accept plain ``numpy`` arrays or ``xarray.DataArray`` objects
of matching shape. Divisions are protected against division-by-zero and
non-finite results using :func:`_safe_divide`, since NoData pixels must
never silently become large positive/negative index values.
"""

from __future__ import annotations

from typing import TypeVar

import numpy as np

ArrayLike = TypeVar("ArrayLike")

#: Small constant added to denominators to avoid exact division by zero.
DIVISION_EPSILON = 1.0e-10


def _safe_divide(numerator, denominator):
    """Divide two arrays, returning NaN wherever the result is not finite.

    Args:
        numerator: Numerator array.
        denominator: Denominator array.

    Returns:
        ``numerator / denominator`` with a small epsilon added to the
        denominator's magnitude and non-finite results replaced by NaN.
    """
    is_xarray = hasattr(denominator, "where")
    if is_xarray:
        safe_denominator = denominator.where(denominator != 0, DIVISION_EPSILON)
        result = numerator / safe_denominator
        return result.where(np.isfinite(result))
    denominator = np.asarray(denominator, dtype="float64")
    numerator = np.asarray(numerator, dtype="float64")
    safe_denominator = np.where(denominator == 0, DIVISION_EPSILON, denominator)
    result = numerator / safe_denominator
    return np.where(np.isfinite(result), result, np.nan)


def mndwi(green, swir1):
    """Modified Normalized Difference Water Index.

    Args:
        green: Green reflectance band.
        swir1: SWIR1 reflectance band.

    Returns:
        MNDWI array, same shape as inputs.
    """
    return _safe_divide(green - swir1, green + swir1)


def ui(swir2, nir):
    """Urban Index.

    Args:
        swir2: SWIR2 reflectance band.
        nir: NIR reflectance band.

    Returns:
        UI array, same shape as inputs.
    """
    return _safe_divide(swir2 - nir, swir2 + nir)


def vr_nir_bi(red, nir):
    """Visible red - NIR Built-up Index.

    Args:
        red: Red reflectance band.
        nir: NIR reflectance band.

    Returns:
        VrNIR-BI array, same shape as inputs.
    """
    return _safe_divide(red - nir, red + nir)


def vg_nir_bi(green, nir):
    """Visible green - NIR Built-up Index.

    Args:
        green: Green reflectance band.
        nir: NIR reflectance band.

    Returns:
        VgNIR-BI array, same shape as inputs.
    """
    return _safe_divide(green - nir, green + nir)


def ndbi(swir1, nir):
    """Normalized Difference Built-up Index (optional index).

    Args:
        swir1: SWIR1 reflectance band.
        nir: NIR reflectance band.

    Returns:
        NDBI array, same shape as inputs.
    """
    return _safe_divide(swir1 - nir, swir1 + nir)


def ibi(swir1, nir, red, green):
    """Index-based Built-up Index (optional index).

    Args:
        swir1: SWIR1 reflectance band.
        nir: NIR reflectance band.
        red: Red reflectance band.
        green: Green reflectance band.

    Returns:
        IBI array, same shape as inputs.
    """
    a_term = _safe_divide(2 * swir1, swir1 + nir)
    b_term = _safe_divide(nir, nir + red) + _safe_divide(green, green + swir1)
    return _safe_divide(a_term - b_term, a_term + b_term)
