from datetime import date
import math

import pytest

from src.valuation.credit import corporate_bond, credit_report, solve_z
from src.valuation.curves import Svensson

CURVE = Svensson(date(2026, 10, 23), 4, 0, 0, 0, 1, 1)
BOND = corporate_bond(CURVE, date(2024, 1, 15), date(2031, 1, 15), 5, 1000, "30e-360")


@pytest.mark.parametrize("z", [-40, 0, 175, 700])
def test_spread_roundtrip(z):
    out = credit_report(BOND, CURVE, spread_bp=z)
    assert solve_z(BOND, out["clean_per_100"]) == pytest.approx(z)
    assert out["accrued_per_100"] == pytest.approx(5 * 98 / 360)
    assert out["spread_dv01_usd"] > 0
    if z > 0:
        assert out["clean_per_100"] < BOND.clean


def test_hazard_limiting_cases():
    def credit(h, r):
        return credit_report(BOND, CURVE, hazard_pct=h, recovery_pct=r)
    assert credit(0, 40)["dirty_per_100"] == pytest.approx(BOND.dirty)
    assert credit(2, 0)["dirty_usd"] == pytest.approx(credit_report(BOND, CURVE, spread_bp=200)["dirty_usd"])
    assert credit(2, 40)["dirty_usd"] > credit(2, 0)["dirty_usd"]
    assert credit(2, 40)["cumulative_model_default_probability"] == pytest.approx(1-math.exp(-.02*BOND.times[-1]))
    for kwargs in [dict(hazard_pct=2), dict(hazard_pct=1, recovery_pct=110),
                   dict(clean=90, spread_bp=1), dict(spread_bp=1, recovery_pct=0),
                   dict(spread_bp=math.nan), dict(clean=-1)]:
        with pytest.raises(ValueError):
            credit_report(BOND, CURVE, **kwargs)
