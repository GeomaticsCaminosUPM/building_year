"""Map a building's construction/last-modification year to a seismic
``code_quality`` label, per country.

The mapping itself is data, not code: it lives in ``code/year/data/
code_quality_year_map.json`` (the canonical copy for this workspace) as
``{country: {era_start_year: label}}``, and is loaded once at import time
into :data:`CODE_ERAS`. Keeping it as a standalone JSON file means other
repos in this workspace (notably ``code/data``'s ``dataset_tools``) can
carry a verbatim copy and apply the exact same ladder without taking a
runtime dependency on this package.

The labels are ordinal: ``pre_code < low_code < medium_code < high_code``.
A country's table lists only the eras it actually has (Guatemala, for
instance, stops at ``low_code``); anything built before the earliest era
start listed for a country is ``pre_code``.

Following this package's convention (see :mod:`building_year.config`'s
docstring), this is a small, documented, self-contained module next to the
logic that uses it rather than an entry in a central config object. It is
additive: none of the pipelines import it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

# code/year/src/building_year/code_quality.py -> code/year/data/
CODE_QUALITY_YEAR_MAP_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "code_quality_year_map.json"
)


def _load_code_eras(path: Path = CODE_QUALITY_YEAR_MAP_PATH) -> dict[str, dict[int, str]]:
    """{country: {era start year (int): code_quality label}} from the JSON.

    JSON object keys are always strings, so the era years are converted
    back to ``int`` here — callers compare them against real years.
    """
    with open(path) as f:
        raw = json.load(f)
    return {
        country: {int(year): label for year, label in eras.items()}
        for country, eras in raw.items()
    }


#: {country: {era start year: code_quality label}}. Anything built before a
#: country's smallest listed era year is ``pre_code``.
CODE_ERAS: dict[str, dict[int, str]] = _load_code_eras()

#: Ordinal ladder, weakest to strongest.
VALID_CODE_QUALITY = ("pre_code", "low_code", "medium_code", "high_code")

#: How far before the first era a ``pre_code`` building is assumed to have
#: been built, when reverse-mapping a label back to a year. Lossy by
#: construction — ``pre_code`` covers everything from antiquity to the
#: first code, so any single year is a stand-in for that whole open range.
PRE_CODE_LOOKBACK_YEARS = 20


def _resolve_eras(country: Optional[str], eras: Optional[dict] = None) -> dict:
    """Either an explicit ``{start_year: label}`` table, or the one listed
    for ``country`` in :data:`CODE_ERAS`."""
    if eras is not None:
        return eras
    if country is None:
        raise ValueError("must supply either `country` or an explicit `eras` table")
    if country not in CODE_ERAS:
        raise KeyError(
            f"unknown country {country!r}; known: {sorted(CODE_ERAS)} "
            f"(add it to {CODE_QUALITY_YEAR_MAP_PATH.name})"
        )
    return CODE_ERAS[country]


def code_quality_from_year(
    country: Optional[str], year: Optional[int], eras: Optional[dict] = None
) -> Optional[str]:
    """Seismic ``code_quality`` label for a building built in ``year``.

    Walks the country's era starts ascending and keeps the label of the
    largest era start that is still ``<= year``; if none is, the building
    predates the country's first code and is ``pre_code``. ``None`` in,
    ``None`` out.
    """
    if year is None:
        return None
    resolved = _resolve_eras(country, eras)
    label = "pre_code"
    for era_year in sorted(resolved):
        if year >= era_year:
            label = resolved[era_year]
    return label


def year_from_code_quality(
    country: Optional[str], code_quality: Optional[str], eras: Optional[dict] = None
) -> Optional[int]:
    """Reverse mapping: the first year of the era a label denotes.

    Lossy — an era spans many years and this picks its first one
    (``pre_code`` maps to :data:`PRE_CODE_LOOKBACK_YEARS` before the
    country's earliest era). Only meant as a last-resort fallback, and
    callers should say so when they use it. Returns ``None`` for a label
    the country's table doesn't contain.
    """
    if code_quality is None:
        return None
    resolved = _resolve_eras(country, eras)
    if code_quality == "pre_code":
        return min(resolved) - PRE_CODE_LOOKBACK_YEARS
    for era_year, label in resolved.items():
        if label == code_quality:
            return era_year
    return None
