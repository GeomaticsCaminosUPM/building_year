"""Unit tests for the rule-based change-type classifier."""

from __future__ import annotations

from building_year.changes.typing import ChangeTypeInputs, classify_change_type


def test_insufficient_data_when_change_detected_unknown():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=None, ui_before=None, ui_after=0.2, supporting_index_count=2, valid_pixel_count=5)
    )
    assert result == "insufficient_data"


def test_indeterminate_when_change_detected_but_no_ui_values():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=True, ui_before=None, ui_after=0.2, supporting_index_count=2, valid_pixel_count=5)
    )
    assert result == "indeterminate"


def test_no_change_when_not_detected():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=False, ui_before=0.1, ui_after=0.1, supporting_index_count=0, valid_pixel_count=5)
    )
    assert result == "no_change"


def test_new_construction_rule():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=True, ui_before=-0.05, ui_after=0.2, supporting_index_count=2, valid_pixel_count=5)
    )
    assert result == "new_construction"


def test_demolition_rule():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=True, ui_before=0.25, ui_after=-0.05, supporting_index_count=2, valid_pixel_count=5)
    )
    assert result == "demolition"


def test_rehabilitation_rule():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=True, ui_before=0.15, ui_after=0.3, supporting_index_count=2, valid_pixel_count=5)
    )
    assert result == "rehabilitation"


def test_indeterminate_with_single_index_support():
    result = classify_change_type(
        ChangeTypeInputs(change_detected=True, ui_before=-0.05, ui_after=0.2, supporting_index_count=0, valid_pixel_count=5)
    )
    assert result == "indeterminate"
