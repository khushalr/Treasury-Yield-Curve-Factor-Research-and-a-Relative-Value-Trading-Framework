from datetime import datetime
from pathlib import Path

import numpy as np

from scripts.dashboard import due
from src.desk import report
from src.desk.feeds import NY, load_table
from src.valuation.scenarios import historical_moves


def test_pca_aligned_with_cash_engine():
    table = load_table(Path("feds200628.csv"), "fed")
    values = report.series(table, "fed")
    assert len(values) == 504
    for row in (values[-252], values[-1]):
        moves, meta = historical_moves(table, "fed", report.date.fromisoformat(row["day"]), 252)
        assert meta["last_level_date"] < row["day"]
        np.testing.assert_allclose(row["pca"]["shares"], meta["variance_fraction"], atol=1e-7)
        for i in range(3):
            np.testing.assert_allclose(row["pca"]["moves"][i], moves[f"PC{i+1}_plus_1sd"], atol=1e-6)


def test_weekday_watch_once_per_day():
    day = datetime(2026, 12, 23, 18, 30, tzinfo=NY)
    assert due(day, None)
    assert not due(day.replace(minute=29), None)
    assert not due(day, day.date())
    assert not due(day.replace(day=26), None)


def test_embedded_data_cannot_end_script(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "dataset", lambda _: {"name":"</script><script>evil()"})
    file = tmp_path / "report.html"
    report.build(None, file)
    html = file.read_text()
    assert "</script><script>evil()" not in html
    assert "/*DATA*/" not in html and "/*desk.js*/" not in html
    assert html.count("</script>") == 2
