from datetime import date
from pathlib import Path
import math

import pandas as pd
import pytest

from src.valuation.curves import KEYS, Svensson, curve_on, load_table

DAY = date(2026, 10, 23)


def test_fed_reconstruction():
    table = load_table(Path("feds200628.csv"), "fed")
    for day in [date(1961, 6, 14), DAY, date(2026, 12, 18)]:
        model = curve_on(table, day, "fed")
        for year in range(1, 31):
            published = table.loc[pd.Timestamp(day), f"SVENY{year:02d}"]
            if pd.notna(published):
                assert model.zero(year) * 100 == pytest.approx(published, abs=.000051)
    with pytest.raises(ValueError):
        curve_on(table, date(2100, 1, 1), "fed")


def test_parameter_limits():
    curve = Svensson(DAY, 5, -2, 1, 0, 1, -999.99)
    assert curve.zero(0) == pytest.approx(.03)
    assert curve.zero(1e-12) == pytest.approx(.03)
    with pytest.raises(ValueError):
        Svensson(DAY, 5, -2, 1, 1, 1, -999.99)
    with pytest.raises(ValueError):
        curve.zero(-1)


def test_daily_par_repricing(tmp_path):
    path = tmp_path / "cmt.csv"
    data = {"Date": "10/23/2026", "6 Mo": 3., **{f"{y} Yr": 3+y/20 for y in KEYS}}
    pd.DataFrame([data]).to_csv(path, index=False)
    table = load_table(path, "cmt")
    curve = curve_on(table, DAY, "cmt")
    for y in KEYS:
        dfs = [math.exp(-curve.zero(i/2)*i/2) for i in range(1, 2*y+1)]
        assert sum(dfs) * data[f"{y} Yr"] / 2 + 100 * dfs[-1] == pytest.approx(100)
    table["7 Yr"] = float("nan")
    with pytest.raises(ValueError):
        curve_on(table, DAY, "cmt")
