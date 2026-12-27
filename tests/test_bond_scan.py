from datetime import date

import pytest

from src.research.cash_treasury import TreasuryNote
from src.valuation.curves import Svensson
from src.valuation.pricing import BondPV
from src.valuation.scan import scan


def test_rank_signed_residuals_and_require_matching_quotes(tmp_path):
    day = date(2026, 10, 23)
    curve = Svensson(day, 4, 0, 0, 0, 1, 1)
    notes = {}
    lines = ["as_of,cusip,bid_clean,ask_clean,source"]
    for i, gap in enumerate([.01, -1, 2]):
        key = f"EXAMPLE0{i}"
        note = TreasuryNote(key, day, date(2031, 10, 23), 4, "5Y")
        notes[key] = note
        mid = BondPV.build(note, curve).clean - gap
        lines.append(f"{day},{key},{mid-.02},{mid+.02},test fixture")
    path = tmp_path / "quotes.csv"
    path.write_text("\n".join(lines))
    rows = scan(notes, curve, path)
    assert [r["relative_to_model"] for r in rows] == ["cheap", "rich", "inside spread"]
    assert rows[0]["residual_per_100"] == pytest.approx(2)
    assert rows[1]["outside_spread_bp_dv01"] < 0
    assert rows[2]["outside_spread_bp_dv01"] == 0
    with pytest.raises(ValueError, match="Missing security"):
        scan({}, curve, path)
    path.write_text("\n".join(lines).replace("2026-10-23", "2026-10-22"))
    with pytest.raises(ValueError, match="date"):
        scan(notes, curve, path)
