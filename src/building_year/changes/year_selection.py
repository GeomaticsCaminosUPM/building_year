"""Determine the most likely change year from a per-building score series.

Comparing only a first and a last image can reveal that a building changed,
but not when. This module builds a per-building time series of the
aggregated change score across all year intervals and looks for the
largest *persistent* break: a jump in score that is sustained for at least
``minimum_persistent_years`` subsequent intervals, rather than a single
isolated spike (which is more likely to be a cloud/shadow/seasonal
artifact). Because the true change could have happened anywhere within the
interval bracketed by the break, the interval bounds are always kept
alongside the single conventional ``rs_changeYear`` value (the interval's end
year), together with an uncertainty measured in years.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ChangeYearResult:
    """Outcome of the change-year selection procedure for one building.

    Attributes:
        change_detected: Whether persistent change evidence was found.
        change_year: Conventional single-year estimate (interval end year),
            or ``None`` if only first/last observations exist.
        change_year_status: ``"resolved"``, ``"interval_only"`` or
            ``"no_change"``.
        change_interval_start: Start year of the change interval.
        change_interval_end: End year of the change interval.
        change_year_uncertainty: Half-width, in years, of the change
            interval.
        change_confidence: Heuristic confidence in ``[0, 1]``.
    """

    change_detected: bool | None
    change_year: int | None
    change_year_status: str
    change_interval_start: int | None
    change_interval_end: int | None
    change_year_uncertainty: int | None
    change_confidence: float


def select_change_year(
    years: list[int],
    scores: list[float],
    changed_fractions: list[float],
    minimum_changed_pixel_fraction: float = 0.10,
    minimum_persistent_years: int = 2,
    smoothing_window: int = 3,
) -> ChangeYearResult:
    """Select the most likely change year from a per-building score series.

    Args:
        years: End year of each interval, ascending, e.g. ``[2001, 2002, ...]``.
        scores: Combined change score for the building at each interval
            (e.g. ``percentile_95_change_score`` or ``mean_change_score``).
        changed_fractions: Fraction of the building's pixels flagged as
            changed at each interval.
        minimum_changed_pixel_fraction: Minimum changed-pixel fraction for
            an interval to be considered a change candidate.
        minimum_persistent_years: Minimum number of subsequent intervals
            that must also show elevated evidence for a break to be
            considered persistent rather than a spike.
        smoothing_window: Width, in intervals, of the moving-average
            smoothing applied to the score series before break detection.

    Returns:
        A :class:`ChangeYearResult` describing the detected change (if
        any).
    """
    if len(years) == 0:
        return ChangeYearResult(None, None, "no_change", None, None, None, 0.0)

    scores_arr = np.array(scores, dtype="float64")
    fractions_arr = np.array(changed_fractions, dtype="float64")

    if len(years) == 1:
        detected = fractions_arr[0] >= minimum_changed_pixel_fraction
        return ChangeYearResult(
            change_detected=bool(detected) if not np.isnan(fractions_arr[0]) else None,
            change_year=None,
            change_year_status="interval_only",
            change_interval_start=years[0],
            change_interval_end=years[0],
            change_year_uncertainty=None,
            change_confidence=float(np.nan_to_num(scores_arr[0])) if detected else 0.0,
        )

    smoothed = _moving_average(scores_arr, smoothing_window)
    candidate_idx = _largest_persistent_break(
        smoothed, fractions_arr, minimum_changed_pixel_fraction, minimum_persistent_years
    )

    if candidate_idx is None:
        return ChangeYearResult(
            change_detected=False,
            change_year=None,
            change_year_status="no_change",
            change_interval_start=None,
            change_interval_end=None,
            change_year_uncertainty=None,
            change_confidence=0.0,
        )

    interval_start = years[candidate_idx - 1] if candidate_idx > 0 else years[0]
    interval_end = years[candidate_idx]
    uncertainty = max(1, (interval_end - interval_start))
    magnitude = float(np.nan_to_num(smoothed[candidate_idx]))
    confidence = float(np.clip(magnitude / (magnitude + 3.0), 0.0, 1.0))

    return ChangeYearResult(
        change_detected=True,
        change_year=interval_end,
        change_year_status="resolved",
        change_interval_start=interval_start,
        change_interval_end=interval_end,
        change_year_uncertainty=uncertainty,
        change_confidence=confidence,
    )


def _moving_average(values: np.ndarray, window: int) -> np.ndarray:
    """Apply a centered moving average, ignoring NaNs.

    Args:
        values: 1D array of values.
        window: Window size in samples; values < 2 disable smoothing.

    Returns:
        Smoothed array, same length as input.
    """
    if window < 2 or len(values) < 2:
        return values
    half = window // 2
    smoothed = np.copy(values)
    for i in range(len(values)):
        lo, hi = max(0, i - half), min(len(values), i + half + 1)
        window_values = values[lo:hi]
        finite = window_values[np.isfinite(window_values)]
        smoothed[i] = np.mean(finite) if finite.size else np.nan
    return smoothed


def _largest_persistent_break(
    scores: np.ndarray,
    changed_fractions: np.ndarray,
    minimum_changed_pixel_fraction: float,
    minimum_persistent_years: int,
) -> int | None:
    """Find the index of the largest break that persists afterward.

    Args:
        scores: Smoothed score series.
        changed_fractions: Changed-pixel fraction per interval.
        minimum_changed_pixel_fraction: Threshold to call an interval a
            change candidate.
        minimum_persistent_years: How many following intervals must also
            qualify as change candidates.

    Returns:
        Index of the selected break in the series, or ``None`` if no
        persistent break is found.
    """
    n = len(scores)
    candidates = changed_fractions >= minimum_changed_pixel_fraction
    best_idx, best_score = None, -np.inf

    for i in range(n):
        if not candidates[i]:
            continue
        following = candidates[i : min(n, i + 1 + minimum_persistent_years)]
        if following.sum() < min(minimum_persistent_years, n - i):
            continue
        score_i = np.nan_to_num(scores[i], nan=-np.inf)
        if score_i > best_score:
            best_score = score_i
            best_idx = i

    return best_idx
