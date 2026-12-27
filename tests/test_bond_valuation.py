from datetime import date
import json
import math

import pytest

from scripts.bonds import main
from src.research.cash_treasury import TreasuryNote
from src.valuation.curves import Svensson
from src.valuation.pricing import BondPV, treasury_catalog

DAY = date(2026, 10, 23)
FLAT = Svensson(DAY, 4, 0, 0, 0, 1, 1)
NOTE = treasury_catalog(None, DAY)["91282CJJ1"]
ARGS = ["--as-of", str(DAY), "--cusip", NOTE.cusip]


def test_single_payment_and_face():
    note = TreasuryNote("TEST", DAY, date(2027, 4, 23), 4, "test")
    pv = BondPV.build(note, FLAT, 5000)
    assert pv.accrued == 0
    assert pv.usd(pv.clean) == pytest.approx(5100 * math.exp(-.04 * 182 / 365.25))
    for face in [0, -100, math.nan]:
        with pytest.raises(ValueError):
            BondPV.build(note, FLAT, face)


def test_price_command(capsys):
    main(["price", *ARGS])
    result = json.loads(capsys.readouterr().out)
    assert result["accrued_usd"] == pytest.approx(19.6875)
    assert result["dirty_usd"] == pytest.approx(result["clean_usd"] + result["accrued_usd"])
    assert 970 < result["clean_usd"] < 980
    with pytest.raises(SystemExit):
        main(["price", *ARGS[:-1], "UNKNOWN"])


def test_catalog(tmp_path):
    f = tmp_path / "auction.json"
    row = dict(cusip=NOTE.cusip, security_type="Note", issue_date=str(NOTE.issue_date),
               auction_date="2023-11-08", maturity_date=str(NOTE.maturity_date), int_rate="4.5")
    f.write_text(json.dumps({"as_of": str(DAY), "records": [row, row]}))
    assert treasury_catalog(f, DAY)[NOTE.cusip].coupon_percent == 4.5
    with pytest.raises(ValueError):
        treasury_catalog(f, date(2026, 10, 22))
    f.write_text(json.dumps({"as_of": str(DAY), "records": [row, dict(row, int_rate="4.6")]}))
    with pytest.raises(ValueError):
        treasury_catalog(f, DAY)
