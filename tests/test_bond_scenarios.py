from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.valuation.curves import curve_on, load_table
from src.valuation.pricing import BondPV, treasury_catalog
from src.valuation.scenarios import scenarios


def test_repricing_and_strict_pca_cutoff():
    day = date(2026, 10, 23)
    table = load_table(Path("feds200628.csv"), "fed")
    curve = curve_on(table, day, "fed")
    bond = BondPV.build(treasury_catalog(None, day)["91282CJJ1"], curve)
    report = scenarios(bond, table, "fed")
    rows = report["scenarios"]
    assert len(rows) == 10
    assert rows["parallel_up"]["change_usd"] < 0 < rows["parallel_down"]["change_usd"]
    assert rows["steepener"]["zero_shift_bp"]["7"] == 0
    assert report["pca"]["last_level_date"] < str(day)
    assert rows["PC1_plus_1sd"]["change_usd"] < 0
    table.loc[table.index >= pd.Timestamp(day), "BETA0"] = np.nan
    assert scenarios(bond, table, "fed") == report
    with pytest.raises(ValueError):
        scenarios(bond, table.tail(3), "fed")
    assert len(scenarios(bond, None, "fed", window=None)["scenarios"]) == 4
