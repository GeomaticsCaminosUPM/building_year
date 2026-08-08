"""Per-pixel combined change score from multiple spectral indices.

For a given year interval, each of the four primary index absolute
differences is standardized against a robust AOI statistic (median and
median absolute deviation, MAD, which are far less sensitive to the small
number of extreme outlier pixels found in cloud/shadow residuals than the
mean and standard deviation). A pixel "supports" change on a given index
when its standardized difference exceeds the configured percentile
threshold for that index. The combined score is the mean of the
standardized values across indices, and pixels are only treated as strong
change evidence when at least ``minimum_supporting_indices`` indices agree,
unless a single index shows an exceptionally strong anomaly and
``allow_single_index_strong_change`` is enabled.
"""

from __future__ import annotations

import numpy as np
import xarray as xr

from building_year.changes.difference import YearInterval

_ROBUST_MAD_SCALE = 1.4826  # scales MAD to be comparable to a normal std-dev


def _robust_standardize(values: np.ndarray) -> np.ndarray:
    """Standardize an array using the median/MAD robust estimators.

    Args:
        values: Array of absolute difference values (may contain NaN).

    Returns:
        Array of standardized values, same shape as input, NaN preserved.
    """
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return np.full_like(values, np.nan, dtype="float64")
    median = np.median(finite)
    mad = np.median(np.abs(finite - median))
    scale = mad * _ROBUST_MAD_SCALE
    if scale == 0:
        scale = 1e-6
    return (values - median) / scale


def combined_change_score(
    interval: YearInterval,
    reference_percentile: int = 99,
    minimum_supporting_indices: int = 2,
    single_index_strong_z: float = 6.0,
    allow_single_index_strong_change: bool = True,
) -> xr.Dataset:
    """Compute a combined per-pixel change score for one year interval.

    Args:
        interval: A single :class:`YearInterval` with absolute differences.
        reference_percentile: Percentile of the standardized values (per
            index, over the AOI) used as the "supports change" threshold.
        minimum_supporting_indices: Minimum number of primary indices that
            must exceed their threshold for a pixel to count as strong,
            multi-index evidence of change.
        single_index_strong_z: Standardized value above which a single
            index alone is considered strong enough evidence.
        allow_single_index_strong_change: Whether a single index exceeding
            ``single_index_strong_z`` can flag change without index-count
            support.

    Returns:
        A dataset with variables:

        - ``combined_score``: mean standardized value across indices.
        - ``supporting_index_count``: how many indices exceeded threshold.
        - ``primary_index``: (as an integer code) index with the largest
          standardized anomaly per pixel.
        - ``change_flag``: boolean, whether the pixel is flagged as change
          evidence under the multi-index or single-index-strong rule.
    """
    index_names = list(interval.absolute_differences.data_vars)
    standardized = {}
    thresholds = {}
    for name in index_names:
        values = interval.absolute_differences[name].values
        z = _robust_standardize(values)
        standardized[name] = z
        finite_z = z[np.isfinite(z)]
        thresholds[name] = (
            np.percentile(finite_z, reference_percentile) if finite_z.size else np.inf
        )

    stacked = np.stack([standardized[name] for name in index_names], axis=0)
    exceeds = np.stack(
        [standardized[name] > thresholds[name] for name in index_names], axis=0
    )

    combined_score = np.nanmean(stacked, axis=0)
    supporting_index_count = np.nansum(exceeds, axis=0).astype("int16")
    primary_index_idx = np.nanargmax(np.where(np.isfinite(stacked), stacked, -np.inf), axis=0)

    strong_single = np.nanmax(stacked, axis=0) > single_index_strong_z
    change_flag = supporting_index_count >= minimum_supporting_indices
    if allow_single_index_strong_change:
        change_flag = change_flag | strong_single

    template = interval.absolute_differences[index_names[0]]
    return xr.Dataset(
        {
            "combined_score": (template.dims, combined_score),
            "supporting_index_count": (template.dims, supporting_index_count),
            "primary_index": (template.dims, primary_index_idx),
            "change_flag": (template.dims, change_flag),
        },
        coords=template.coords,
        attrs={"index_names": index_names},
    )
