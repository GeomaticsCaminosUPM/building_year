"""Heuristic classification of the most probable type of change.

This module implements the transparent, rule-based classifier described in
the reference methodology. It is explicitly **not** a calibrated
statistical model: it compares the built-up evidence (proxied here by the
Urban Index, ``UI``) before and after the detected change interval and
applies simple, documented thresholds. The output is one of:
``no_change``, ``new_construction``, ``demolition``, ``rehabilitation``,
``indeterminate`` or ``insufficient_data``. Because a current footprint
layer normally does not contain buildings that have since been demolished,
a ``demolition`` classification is always a signal for manual review rather
than a confirmed fact (it may equally indicate an outdated footprint,
demolition-and-rebuild, or a registration/illumination artifact).

Rule summary:

- ``insufficient_data``: not enough valid pixels or observations to judge.
- ``no_change``: no persistent change interval was found at all.
- ``new_construction``: UI was low before the break and rises persistently
  after it, staying elevated.
- ``demolition``: UI was high (built-up) before the break and drops
  persistently after it.
- ``rehabilitation``: UI stays elevated (built) both before and after, but
  more than one index shows a large, spatially localized shift.
- ``indeterminate``: evidence is mixed, only one index supports the change,
  or the interval is too wide to disambiguate the three classes above.
"""

from __future__ import annotations

from dataclasses import dataclass

CHANGE_TYPES = (
    "no_change",
    "new_construction",
    "demolition",
    "rehabilitation",
    "indeterminate",
    "insufficient_data",
)


@dataclass
class ChangeTypeInputs:
    """Inputs required to classify a building's change type.

    Attributes:
        change_detected: Whether a persistent change was found at all.
        ui_before: Mean Urban Index value in the interval before the break.
        ui_after: Mean Urban Index value in the interval after the break.
        supporting_index_count: Number of primary indices supporting the
            change at the selected break.
        valid_pixel_count: Number of valid pixels available for the
            building at the selected break.
        built_threshold: UI value above which a pixel/building is
            considered "built-up".
        significant_change_threshold: Minimum absolute UI difference to
            call the before/after evidence "significantly different".
    """

    change_detected: bool | None
    ui_before: float | None
    ui_after: float | None
    supporting_index_count: int
    valid_pixel_count: int
    built_threshold: float = 0.0
    significant_change_threshold: float = 0.08


def classify_change_type(inputs: ChangeTypeInputs) -> str:
    """Classify the most probable change type using transparent rules.

    Args:
        inputs: The :class:`ChangeTypeInputs` gathered for one building at
            its selected change interval.

    Returns:
        One of the values in :data:`CHANGE_TYPES`.
    """
    if inputs.valid_pixel_count < 1 or inputs.change_detected is None:
        return "insufficient_data"

    if inputs.change_detected is False:
        return "no_change"

    if inputs.ui_before is None or inputs.ui_after is None:
        return "indeterminate"

    delta = inputs.ui_after - inputs.ui_before
    was_built_before = inputs.ui_before > inputs.built_threshold
    is_built_after = inputs.ui_after > inputs.built_threshold

    if inputs.supporting_index_count < 1:
        return "indeterminate"

    significant = abs(delta) >= inputs.significant_change_threshold

    if not significant:
        return "indeterminate"

    if not was_built_before and is_built_after and delta > 0:
        return "new_construction"

    if was_built_before and not is_built_after and delta < 0:
        return "demolition"

    if was_built_before and is_built_after and inputs.supporting_index_count >= 2:
        return "rehabilitation"

    return "indeterminate"
