"""Multi-temporal change detection: differencing, scoring, typing and year selection."""

from building_year.changes.aggregate import aggregate_change_score_per_building
from building_year.changes.difference import annual_index_differences
from building_year.changes.scoring import combined_change_score
from building_year.changes.typing import classify_change_type
from building_year.changes.year_selection import select_change_year

__all__ = [
    "annual_index_differences",
    "combined_change_score",
    "aggregate_change_score_per_building",
    "select_change_year",
    "classify_change_type",
]
