from datetime import date, datetime, timezone
import json
from pathlib import Path
import pytest

from src.desk import feeds


DAY = date(2026, 12, 24)


def test_xml_only_accepts_complete_unique_rates():
    fields = "".join(f"<{key}>4.25</{key}>" for key in feeds.FIELDS.values())
    row = f"<properties><NEW_DATE>2026-12-24T00:00:00</NEW_DATE>{fields}</properties>"
    def parse(rows):
        payload = f"<feed><title>DailyTreasuryYieldCurveRateData</title>{rows}</feed>"
        return feeds.treasury_year(payload.encode(), 2026, DAY)
    assert parse(row)[DAY]["7 Yr"] == 4.25
    for bad in (row+row, row.replace("4.25", "NaN"), row.replace("12-24", "12-28")):
        with pytest.raises(ValueError):
            parse(bad)


def test_fed_snapshot_consistency():
    table = feeds.load_table(Path("feds200628.csv"), "fed")
    day = table.index[-1].date()
    assert feeds.validate_rates(table, "fed", day) == str(day)
    table.loc[table.index[-1], "BETA0"] += 1
    with pytest.raises(ValueError, match="reconstruction"):
        feeds.validate_rates(table, "fed", day)


def test_failed_vintage_does_not_move_pointer(tmp_path, monkeypatch):
    state = {"cmt": "2026-12-24"}
    def fixture(folder, today, fetch):
        return {"dates": state}
    monkeypatch.setattr(feeds, "collect", fixture)
    args = dict(now=datetime(2026, 12, 24, 22, tzinfo=timezone.utc), fetch=lambda _: b"")
    folder = feeds.refresh(tmp_path, **args)
    state["cmt"] = "2026-12-23"
    with pytest.raises(ValueError, match="regressed"):
        feeds.refresh(tmp_path, **args)
    assert feeds.latest(tmp_path) == folder
    state["cmt"] = "2026-12-24"
    with pytest.raises(FileNotFoundError):
        feeds.refresh(tmp_path, tmp_path/"absent.csv", **args)
    assert feeds.latest(tmp_path) == folder
    assert len(list(tmp_path.glob("run-*"))) == 1


def test_quotes_attached_to_exact_session_only(tmp_path):
    stamp = "2026-10-23"
    (tmp_path / "notes.json").write_bytes(Path("examples/bonds/auctions.json").read_bytes())
    table = feeds.pd.DataFrame([{"Date": stamp, **dict.fromkeys(feeds.FIELDS, 4)}])
    table.to_csv(tmp_path / "cmt.csv", index=False)
    meta = {"dates": {"cmt": stamp}}
    feeds.add_quotes(tmp_path, Path("examples/bonds/quotes.csv"), meta)
    assert meta["quotes"] == 3
    stale = tmp_path / "other.csv"
    stale.write_text((tmp_path / "quotes.csv").read_text().replace(stamp, "2026-10-22"))
    with pytest.raises(ValueError, match="date"):
        feeds.add_quotes(tmp_path, stale, meta)


def test_auction_normalization_excludes_unissued():
    item = dict(securityType="Note", cusip="DEMO00001", securityTerm="7-Year",
                interestRate="4.25", issueDate="2026-12-15", maturityDate="2033-12-15",
                competitiveAuctionCloseDate="2026-12-08")
    assert len(feeds.auction_rows(json.dumps([item, dict(item, issueDate="2026-12-31")]), DAY)) == 1
    with pytest.raises(ValueError):
        feeds.auction_rows(json.dumps([dict(item, maturityDate="2026-12-01")]), DAY)
