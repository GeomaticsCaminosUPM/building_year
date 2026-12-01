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
