"""Compute the full set of spectral indices for one annual composite.

Wraps the pure formulas in :mod:`building_year.indices.formulas` to turn a
single annual composite (an ``xarray.Dataset`` with ``green``/``red``/
``nir``/``swir1``/``swir2`` variables, as produced by
:func:`building_year.imagery.composites.build_annual_composites`) into a
dataset of index layers. The four primary indices (MNDWI, UI, VrNIR-BI,
VgNIR-BI) are always computed; NDBI and IBI are optional and disabled by
default, matching the reference methodology.
"""

from __future__ import annotations

import xarray as xr

from building_year.indices.formulas import ibi, mndwi, ndbi, ui, vg_nir_bi, vr_nir_bi

PRIMARY_INDICES = ("MNDWI", "UI", "VrNIR_BI", "VgNIR_BI")
OPTIONAL_INDICES = ("NDBI", "IBI")


def compute_indices(
    composite: xr.Dataset,
    include_optional: bool = False,
) -> xr.Dataset:
    """Compute spectral indices for a single annual composite.

    Args:
        composite: Annual composite with ``green``, ``red``, ``nir``,
            ``swir1`` and ``swir2`` variables.
        include_optional: If ``True``, also compute the optional NDBI and
            IBI indices.

    Returns:
        A dataset with one variable per index (``MNDWI``, ``UI``,
        ``VrNIR_BI``, ``VgNIR_BI``, and optionally ``NDBI``, ``IBI``),
        clipped to the ``[-1, 1]`` range that these normalized-difference
        formulas are mathematically bounded to.
    """
    green, red, nir, swir1, swir2 = (
        composite["green"],
        composite["red"],
        composite["nir"],
        composite["swir1"],
        composite["swir2"],
    )

    indices = xr.Dataset(
        {
            "MNDWI": mndwi(green, swir1),
            "UI": ui(swir2, nir),
            "VrNIR_BI": vr_nir_bi(red, nir),
            "VgNIR_BI": vg_nir_bi(green, nir),
        }
    )
    if include_optional:
        indices["NDBI"] = ndbi(swir1, nir)
        indices["IBI"] = ibi(swir1, nir, red, green)

    for name in indices.data_vars:
        indices[name] = indices[name].clip(min=-1.0, max=1.0)

    return indices
