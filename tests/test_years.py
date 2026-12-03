import pytest
import numpy as np
import pandas as pd

from building_year.years import compose_years


def test_compose_rules():
    df = pd.DataFrame({
        "cadaster_year": [1950, np.nan, np.nan, np.nan, 5],
        "rs_firstConstructionYear": [1990, 1980, 2000, np.nan, 1970],
        "rs_changeDetected": [True, True, True, True, False],
        "rs_changeYear": [2010, 2015, 1995, 2012, np.nan],
    })
    o = compose_years(df)
    assert o["year"].tolist()[:1] == [1950]
    assert o["rs_firstConstructionYear"].tolist()[:3] == [1990, 1980, 2000]  # remote-sensing values, untouched
    assert np.isnan(o["rs_lastModificationYear"][0])  # cadaster: no RS change
    assert o["rs_lastModificationYear"][1] == 2015
    assert np.isnan(o["rs_lastModificationYear"][2])  # change before first
    assert o["year"].tolist()[:2] == [1950, 2015]
    assert o["year"][3] == 2012 and o["yearSource"][3] == "remote_sensing"
    assert o["rs_firstConstructionYear"][4] == 1970  # invalid cadaster year ignored
    assert o["yearSource"].tolist()[:2] == ["cadaster", "remote_sensing"]


def test_all_missing():
    o = compose_years(pd.DataFrame({"a": [1]}))
    assert np.isnan(o["year"][0]) and o["yearSource"][0] == "none"


def test_survey_year_ranks_between_cadaster_and_remote_sensing():
    df = pd.DataFrame({
        "cadaster_year": [1950, np.nan, np.nan, np.nan],
        "survey_year": [1960, 1970, np.nan, np.nan],
        "survey_lastModificationYear": [1990, 1995, np.nan, np.nan],
        "rs_firstConstructionYear": [2000, 2000, 1985, np.nan],  # remote sensing
    })
    o = compose_years(df)
    assert o["year"].tolist()[:3] == [1950, 1995, 1985]   # cadaster > survey > remote sensing
    assert o["yearSource"].tolist() == ["cadaster", "survey", "remote_sensing", "none"]
    # rs_* columns only hold remote-sensing values: empty where cadaster or survey decided
    assert np.isnan(o["rs_lastModificationYear"][1]) and o["rs_firstConstructionYear"][2] == 1985


def test_cadaster_first_construction_year_wins_over_cadaster_year():
    df = pd.DataFrame({"cadaster_year": [1980], "cadaster_firstConstructionYear": [1950],
                       "cadaster_lastModificationYear": [1999]})
    o = compose_years(df)
    assert o["year"][0] == 1999 and o["yearSource"][0] == "cadaster"


def test_legacy_column_names_are_renamed_with_a_warning():
    df = pd.DataFrame({"cadaster_first_construction_year": [1950], "cadaster_last_modification_year": [1999]})
    with pytest.warns(UserWarning, match="renamed"):
        o = compose_years(df)
    assert o["year"][0] == 1999 and o["yearSource"][0] == "cadaster"
