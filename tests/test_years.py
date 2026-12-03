import numpy as np
import pandas as pd

from building_year.years import compose_years


def test_compose_rules():
    df = pd.DataFrame({
        "cadaster_year": [1950, np.nan, np.nan, np.nan, 5],
        "first_construction_year": [1990, 1980, 2000, np.nan, 1970],
        "change_detected": [True, True, True, True, False],
        "change_year": [2010, 2015, 1995, 2012, np.nan],
    })
    o = compose_years(df)
    assert o["first_construction_year"].tolist()[:3] == [1950, 1980, 2000]
    assert np.isnan(o["last_modification_year"][0])  # cadaster: no RS change
    assert o["last_modification_year"][1] == 2015
    assert np.isnan(o["last_modification_year"][2])  # change before first
    assert o["year"].tolist()[:2] == [1950, 2015]
    assert o["year"][3] == 2012 and o["year_source"][3] == "remote_sensing"
    assert o["first_construction_year"][4] == 1970  # invalid cadaster year ignored
    assert o["year_source"].tolist()[:2] == ["cadaster", "remote_sensing"]


def test_all_missing():
    o = compose_years(pd.DataFrame({"a": [1]}))
    assert np.isnan(o["year"][0]) and o["year_source"][0] == "none"


def test_survey_year_ranks_between_cadaster_and_remote_sensing():
    df = pd.DataFrame({
        "cadaster_year": [1950, np.nan, np.nan, np.nan],
        "survey_year": [1960, 1970, np.nan, np.nan],
        "survey_last_modification_year": [1990, 1995, np.nan, np.nan],
        "first_construction_year": [2000, 2000, 1985, np.nan],  # remote sensing
    })
    o = compose_years(df)
    assert o["first_construction_year"].tolist()[:3] == [1950, 1970, 1985]   # cadaster > survey > remote sensing
    assert o["year_source"].tolist() == ["cadaster", "survey", "remote_sensing", "none"]
    assert o["last_modification_year"][1] == 1995 and np.isnan(o["last_modification_year"][0])
    assert o["year"][1] == 1995


def test_cadaster_first_construction_year_wins_over_cadaster_year():
    df = pd.DataFrame({"cadaster_year": [1980], "cadaster_first_construction_year": [1950],
                       "cadaster_last_modification_year": [1999]})
    o = compose_years(df)
    assert o["first_construction_year"][0] == 1950 and o["last_modification_year"][0] == 1999
    assert o["year"][0] == 1999 and o["year_source"][0] == "cadaster"
