"""Unit tests for persistent-break change-year selection."""

from __future__ import annotations

from building_year.changes.year_selection import select_change_year


def test_no_change_when_all_fractions_low():
    years = [2001, 2002, 2003, 2004]
    scores = [0.1, 0.2, 0.15, 0.1]
    fractions = [0.01, 0.02, 0.01, 0.02]
    result = select_change_year(years, scores, fractions, minimum_changed_pixel_fraction=0.10)
    assert result.change_detected is False
    assert result.change_year is None


def test_detects_persistent_break():
    years = [2001, 2002, 2003, 2004, 2005]
    scores = [0.1, 0.2, 5.0, 6.0, 5.5]
    fractions = [0.01, 0.02, 0.5, 0.6, 0.55]
    result = select_change_year(
        years, scores, fractions, minimum_changed_pixel_fraction=0.10, minimum_persistent_years=2
    )
    assert result.change_detected is True
    assert result.change_year in (2003, 2004, 2005)
    assert result.change_year_status == "resolved"
    assert 0.0 <= result.change_confidence <= 1.0


def test_single_interval_is_interval_only():
    result = select_change_year([2010], [3.0], [0.5], minimum_changed_pixel_fraction=0.10)
    assert result.change_year_status == "interval_only"
    assert result.change_year is None
    assert result.change_detected is True
