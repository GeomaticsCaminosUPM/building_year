"""Map a building year to a seismic ``codeQuality`` label.

The labels are ordinal: ``pre-code < low-code < medium-code < high-code``.
A year table says from which year each category starts. A building built
before the first listed year is ``pre-code``. A country may list fewer
categories (Guatemala stops at ``low-code``).

Defaults for Costa Rica, Dominican Republic and Guatemala live in
``building_year/data/code_quality_year_map.json`` (shipped as package data) as ``{country: {start_year: label}}``.
Other repos can carry a verbatim copy of that file. For any other country,
or to replace a default, pass your own years. Without a table the result
is empty (NaN). Nothing is guessed.

Own years can be given as a dict ``{label: start_year}`` (for example
``{"low-code": 1974, "medium-code": 1986, "high-code": 2003}``), as a dict
``{country: {label: start_year}}`` or as a JSON file with either shape.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

CODE_QUALITY_YEAR_MAP_PATH = (
    Path(__file__).resolve().parent / "data" / "code_quality_year_map.json"
)

#: Ordinal ladder, weakest to strongest.
VALID_CODE_QUALITY = ("pre-code", "low-code", "medium-code", "high-code")

#: Column name used in the exposure database.
CODE_QUALITY_COLUMN = "codeQuality"

#: Years before the first era assumed for ``pre-code`` in :func:`year_from_code_quality`.
PRE_CODE_LOOKBACK_YEARS = 20

CodeYears = dict | str | Path | None


def _check_labels(labels) -> None:
    """Raise ValueError if a label is not a valid category or is ``pre-code``."""
    for label in labels:
        if label not in VALID_CODE_QUALITY or label == "pre-code":
            raise ValueError(
                f"invalid category {label!r}. Use {list(VALID_CODE_QUALITY[1:])}. "
                "pre-code is everything before the first year."
            )


def _by_year(table: dict) -> dict[int, str]:
    """Return ``{start_year: label}`` from a ``{label: year}`` table."""
    _check_labels(table)
    years = {int(y): label for label, y in table.items()}
    if len(years) != len(table):
        raise ValueError("two categories share the same start year")
    ordered = [years[y] for y in sorted(years)]
    if ordered != [c for c in VALID_CODE_QUALITY[1:] if c in ordered]:
        raise ValueError(
            "start years must grow with the category (low-code < medium-code < high-code)"
        )
    return years


def _load_defaults(
    path: Path = CODE_QUALITY_YEAR_MAP_PATH,
) -> dict[str, dict[int, str]]:
    """Load the default tables as ``{country: {start_year: label}}``."""
    with open(path) as f:
        raw = json.load(f)
    return {c: {int(y): label for y, label in eras.items()} for c, eras in raw.items()}


#: Default tables, ``{country: {start_year: label}}``.
CODE_ERAS: dict[str, dict[int, str]] = _load_defaults()


def resolve_eras(
    country: str | None = None, code_years: CodeYears = None
) -> dict[int, str] | None:
    """Return the ``{start_year: label}`` table to use, or None if there is none.

    Own years win over the defaults.

    Args:
        country: Country name such as ``"costa_rica"``. Matched ignoring case, spaces and hyphens.
        code_years: ``{label: year}``, ``{country: {label: year}}`` or the path to a JSON file with either.

    Returns:
        The table, or None when ``country`` has no own and no default table.
    """
    if isinstance(code_years, (str, Path)):
        with open(code_years) as f:
            code_years = json.load(f)
    if code_years:
        if all(isinstance(v, dict) for v in code_years.values()):
            key = _norm(country)
            own = {_norm(c): t for c, t in code_years.items()}
            if key in own:
                return _by_year(own[key])
        else:
            return _by_year(code_years)
    key = _norm(country)
    for name, eras in CODE_ERAS.items():
        if _norm(name) == key:
            return eras
    return None


def _norm(country: str | None) -> str:
    """Lowercase a country name and drop spaces, hyphens and underscores."""
    return "".join(ch for ch in str(country or "").lower() if ch.isalnum())


def code_quality_from_year(
    country: str | None,
    year: int | None,
    eras: dict | None = None,
    code_years: CodeYears = None,
) -> str | None:
    """Return the ``codeQuality`` label of one building.

    Args:
        country: Country name for the default or own table.
        year: Building year. None or NaN gives None.
        eras: Explicit ``{start_year: label}`` table. Wins over everything else.
        code_years: Own years, see :func:`resolve_eras`.

    Returns:
        A label from :data:`VALID_CODE_QUALITY`, or None if there is no year or no table.
    """
    if year is None or pd.isna(year):
        return None
    table = eras if eras is not None else resolve_eras(country, code_years)
    if not table:
        return None
    label = "pre-code"
    for start in sorted(table):
        if year >= start:
            label = table[start]
    return label


def code_quality_column(
    years: pd.Series,
    country: str | None = None,
    code_years: CodeYears = None,
) -> pd.Series:
    """Return the ``codeQuality`` label for every year of a Series.

    Args:
        years: Building years, NaN allowed.
        country: Country name for the default or own table.
        code_years: Own years, see :func:`resolve_eras`.

    Returns:
        Series named ``codeQuality`` with the same index. All NaN if no table
        exists for the country. Rows without a year are NaN.
    """
    table = resolve_eras(country, code_years)
    out = pd.Series(np.nan, index=years.index, name=CODE_QUALITY_COLUMN, dtype=object)
    if not table:
        return out
    y = pd.to_numeric(years, errors="coerce")
    for i, v in y.items():
        if pd.notna(v):
            out[i] = code_quality_from_year(country, v, eras=table)
    return out


def year_from_code_quality(
    country: str | None,
    code_quality: str | None,
    eras: dict | None = None,
    code_years: CodeYears = None,
) -> int | None:
    """Return the first year of the era a label denotes.

    This is lossy. An era spans many years. ``pre-code`` maps to
    :data:`PRE_CODE_LOOKBACK_YEARS` before the first era.

    Args:
        country: Country name for the default or own table.
        code_quality: Label from :data:`VALID_CODE_QUALITY`.
        eras: Explicit ``{start_year: label}`` table.
        code_years: Own years, see :func:`resolve_eras`.

    Returns:
        The year, or None if the label is missing or not in the table.
    """
    if code_quality is None:
        return None
    table = eras if eras is not None else resolve_eras(country, code_years)
    if not table:
        return None
    if code_quality == "pre-code":
        return min(table) - PRE_CODE_LOOKBACK_YEARS
    for start, label in table.items():
        if label == code_quality:
            return start
    return None
