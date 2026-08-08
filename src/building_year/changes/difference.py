"""Year-over-year spectral index differencing.

For every pair of temporally consecutive valid years (which may be more
than one calendar year apart, e.g. after a gap with no clear observations),
this module computes the signed and absolute difference of each spectral
index layer, together with diagnostic percentiles (95th and 99th, matching
the reference methodology) computed over all valid pixels of the area of
interest. The actual elapsed number of years between the two composites is
always recorded (``interval_years``) so that a two-year and a ten-year gap
are never silently treated the same way.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import xarray as xr


@dataclass
class YearInterval:
    """A single interval between two consecutive valid annual composites.

    Attributes:
        year_start: Year of the earlier composite.
        year_end: Year of the later composite.
        interval_years: Number of years elapsed between the two composites.
        differences: Dataset of per-index signed differences
            (``year_end`` minus ``year_start``).
        absolute_differences: Dataset of per-index absolute differences.
        percentiles: Mapping ``{index_name: {percentile: value}}`` computed
            over all valid pixels of the absolute difference layer.
    """

    year_start: int
    year_end: int
    interval_years: int
    differences: xr.Dataset
    absolute_differences: xr.Dataset
    percentiles: dict[str, dict[int, float]] = field(default_factory=dict)


def annual_index_differences(
    indices_by_year: dict[int, xr.Dataset],
    diagnostic_percentiles: tuple[int, ...] = (95, 99),
) -> list[YearInterval]:
    """Compute signed/absolute index differences for consecutive valid years.

    Args:
        indices_by_year: Mapping of year to an index dataset, as produced by
            :func:`building_year.indices.compute.compute_indices`. Only the
            years present in this mapping are used; missing years are
            skipped rather than interpolated.
        diagnostic_percentiles: Percentiles computed over the AOI for each
            absolute-difference layer.

    Returns:
        A list of :class:`YearInterval`, one per consecutive pair of
        available years, sorted chronologically.
    """
    years = sorted(indices_by_year.keys())
    intervals: list[YearInterval] = []

    for year_start, year_end in zip(years[:-1], years[1:]):
        before = indices_by_year[year_start]
        after = indices_by_year[year_end]
        common_vars = [v for v in before.data_vars if v in after.data_vars]

        differences = xr.Dataset({v: after[v] - before[v] for v in common_vars})
        absolute_differences = xr.Dataset({v: np.abs(differences[v]) for v in common_vars})

        percentiles: dict[str, dict[int, float]] = {}
        for var in common_vars:
            values = absolute_differences[var].values
            valid_values = values[np.isfinite(values)]
            if valid_values.size == 0:
                percentiles[var] = {p: float("nan") for p in diagnostic_percentiles}
                continue
            percentiles[var] = {
                p: float(np.percentile(valid_values, p)) for p in diagnostic_percentiles
            }

        intervals.append(
            YearInterval(
                year_start=year_start,
                year_end=year_end,
                interval_years=year_end - year_start,
                differences=differences,
                absolute_differences=absolute_differences,
                percentiles=percentiles,
            )
        )

    return intervals
