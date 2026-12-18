import json

import numpy as np
import pandas as pd
import pytest

from building_year.code_quality import (
    code_quality_column,
    code_quality_from_year,
    year_from_code_quality,
)


def test_default_costa_rica():
    f = lambda y: code_quality_from_year("costa_rica", y)
    assert [f(1950), f(1974), f(1990), f(2010)] == [
        "pre-code",
        "low-code",
        "medium-code",
        "high-code",
    ]


def test_guatemala_stops_at_low():
    assert code_quality_from_year("Guatemala", 2020) == "low-code"


def test_unknown_country_is_empty():
    assert code_quality_from_year("panama", 2000) is None
    assert code_quality_column(pd.Series([2000]), "panama").isna().all()


def test_own_years_dict_and_override():
    own = {"low-code": 1960, "high-code": 1990}
    assert code_quality_from_year("panama", 1975, code_years=own) == "low-code"
    assert code_quality_from_year("costa_rica", 1975, code_years=own) == "low-code"
    assert code_quality_from_year("costa_rica", 1995, code_years=own) == "high-code"


def test_own_years_per_country_and_file(tmp_path):
    p = tmp_path / "y.json"
    p.write_text(json.dumps({"chile": {"medium-code": 1985}}))
    assert code_quality_from_year("chile", 1990, code_years=p) == "medium-code"
    assert code_quality_from_year("costa_rica", 1990, code_years=p) == "medium-code"


def test_bad_tables():
    with pytest.raises(ValueError):
        code_quality_from_year("x", 2000, code_years={"pre-code": 1900})
    with pytest.raises(ValueError):
        code_quality_from_year(
            "x", 2000, code_years={"low-code": 2000, "high-code": 1990}
        )


def test_column_nan_years():
    s = code_quality_column(pd.Series([1950, np.nan, 2010]), "costa_rica")
    assert s.name == "codeQuality"
    assert s.tolist()[0] == "pre-code" and pd.isna(s[1]) and s[2] == "high-code"


def test_reverse():
    assert year_from_code_quality("costa_rica", "medium-code") == 1986
    assert year_from_code_quality("costa_rica", "pre-code") == 1954


def test_default_year_map_ships_with_package():
    from building_year import code_quality

    path = code_quality.CODE_QUALITY_YEAR_MAP_PATH
    assert path.is_file()
    assert path.parent.name == "data"
    assert path.parent.parent.name == "building_year"
