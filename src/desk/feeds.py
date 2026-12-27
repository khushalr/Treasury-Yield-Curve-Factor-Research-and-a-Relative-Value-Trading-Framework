"""Validated Treasury research vintages. Publish only after all checks pass."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import shutil
from tempfile import mkdtemp
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import pandas as pd

from scripts.update_fed_data import SOURCE as FED, inspect_csv
from src.valuation.curves import KEYS, PARAMS, load_table, curve_on
from src.valuation.pricing import treasury_catalog
from src.valuation.scan import scan

NY = ZoneInfo("America/New_York")
CMT = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
       "pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=")
NOTES = "https://www.treasurydirect.gov/TA_WS/securities/search?format=json&type=Note"
FIELDS = {"6 Mo": "BC_6MONTH", **{f"{k} Yr": f"BC_{k}YEAR" for k in KEYS}}


def download(url):
    limit = 40_000_000 if url in (FED, NOTES) else 2_000_000
    req = Request(url, headers={"User-Agent": "TreasuryResearch/2.0"})
    with urlopen(req, timeout=60) as r:
        payload = r.read(limit + 1)
    if not payload or len(payload) > limit:
        raise ValueError("Unexpected response size.")
    return payload


def treasury_year(payload, year, today):
    if b"<!DOCTYPE" in payload.upper():
        raise ValueError("Unexpected XML document type.")
    tree = ElementTree.fromstring(payload)
    if tree.findtext("{*}title") != "DailyTreasuryYieldCurveRateData":
        raise ValueError("Wrong Treasury series.")
    rows = {}
    for item in tree.findall(".//{*}properties"):
        values = {v.tag.split("}")[-1]: v.text for v in item}
        day = date.fromisoformat(values["NEW_DATE"][:10])
        if day.year != year or day > today or day in rows:
            raise ValueError(f"Invalid or duplicate Treasury date {day}.")
        row = {k: float(values[v]) for k, v in FIELDS.items()}
        if not all(-10 < y < 50 for y in row.values()):
            raise ValueError(f"Invalid Treasury yield on {day}.")
        rows[day] = row
    if year < today.year and len(rows) < 200:
        raise ValueError("Truncated Treasury year.")
    return rows


def auction_rows(payload, today):
    names = dict(cusip="cusip", security_type="securityType", security_term="securityTerm",
                 issue_date="issueDate", auction_date="competitiveAuctionCloseDate",
                 maturity_date="maturityDate", int_rate="interestRate")
    rows = []
    for item in json.loads(payload):
        if item["securityType"] != "Note" or not item.get("interestRate"):
            continue
        if item["issueDate"][:10] > str(today) or item["maturityDate"][:10] <= str(today-timedelta(days=730)):
            continue
        row = {label: item[key] for label, key in names.items()}
        for key in ("issue_date", "auction_date", "maturity_date"):
            row[key] = date.fromisoformat(row[key][:10]).isoformat()
        if not row["auction_date"] <= row["issue_date"] < row["maturity_date"]:
            raise ValueError("Inconsistent auction terms.")
        rows.append(row)
    return rows


def latest(root):
    key = (root / "LATEST").read_text().strip()
    if not key.startswith("run-") or Path(key).name != key:
        raise ValueError("Invalid market vintage.")
    return root / key


def check_dates(days, today, max_age, label):
    if not days or max(days) > today or (today - max(days)).days > max_age:
        raise ValueError(f"Missing, stale or future-dated {label} observations.")


def validate_rates(table, source, today):
    usable = table.dropna(subset=list(PARAMS)) if source == "fed" else table
    days = list(usable.index.date)
    check_dates(days, today, 16 if source == "fed" else 7, source)
    if len(days) < 505 or any((b-a).days > 10 for a, b in zip(days[-505:-1], days[-504:])):
        raise ValueError(f"Insufficient or interrupted {source} history.")
    for day in days[-510:]:
        model = curve_on(table, day, source)
        if source == "fed":
            row = table.loc[pd.Timestamp(day)]
            for k in KEYS:
                error = abs(model.zero(k)*100 - float(row[f"SVENY{k:02d}"]))
                if not math.isfinite(error) or error > .001:
                    raise ValueError(f"Fed reconstruction failed on {day} at {k}Y.")
    return str(days[-1])


def collect(folder, today, fetch):
    years = range(today.year-3, today.year+1)
    urls = {"fed": FED, "notes": NOTES, **{str(y): CMT+str(y) for y in years}}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {key: pool.submit(fetch, url) for key, url in urls.items()}
        raw = {k: v.result() for k, v in jobs.items()}
    inspect_csv(raw["fed"])
    (folder / "fed.csv").write_bytes(raw["fed"])
    rates = {}
    for y in years:
        rates.update(treasury_year(raw[str(y)], y, today))
    frame = pd.DataFrame.from_dict(rates, orient="index").sort_index()
    frame.to_csv(folder / "cmt.csv", index_label="Date")
    dates = {}
    for name in ("fed", "cmt"):
        data = load_table(folder / f"{name}.csv", name)
        dates[name] = validate_rates(data, name, today)
    records = auction_rows(raw["notes"], today)
    catalog = {"source": NOTES, "as_of": dates["cmt"], "records": records}
    path = folder / "notes.json"
    path.write_text(json.dumps(catalog))
    notes = treasury_catalog(path, date.fromisoformat(dates["cmt"]))
    check_dates([n.issue_date for n in notes.values()], today, 45, "auction")
    if len(notes) < 100:
        raise ValueError("Truncated note catalog.")
    dates["notes"] = str(max(n.issue_date for n in notes.values()))
    return {"dates": dates, "urls": urls, "active_notes": len(notes)}


def add_quotes(folder, quote_path, meta):
    """Optional independent quotes must match the latest CMT observation exactly."""
    day = date.fromisoformat(meta["dates"]["cmt"])
    target = folder / "quotes.csv"
    if quote_path.stat().st_size > 2_000_000:
        raise ValueError("Quote file too large.")
    shutil.copyfile(quote_path, target)
    notes = treasury_catalog(folder / "notes.json", day)
    curve = curve_on(load_table(folder / "cmt.csv", "cmt"), day, "cmt")
    meta["quotes"] = len(scan(notes, curve, target))


def refresh(root=Path("market"), quotes=None, *, fetch=download, now=None):
    """One writer. Keep older vintages available for research or rollback."""
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(NY).date()
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix=now.strftime("run-%Y%m%dT%H%M%S-"), dir=root))
    pointer = root / (folder.name + ".tmp")
    try:
        meta = collect(folder, today, fetch)
        if (root / "LATEST").exists():
            old = json.loads((latest(root) / "manifest.json").read_text())
            if any(day < old["dates"][k] for k, day in meta["dates"].items()):
                raise ValueError("Source regressed. Previous snapshot retained.")
        if quotes:
            add_quotes(folder, quotes, meta)
        meta["retrieved_utc"] = (now if fetch is not download else datetime.now(timezone.utc)).isoformat()
        (folder / "manifest.json").write_text(json.dumps(meta, indent=2))
        pointer.write_text(folder.name)
        os.replace(pointer, root / "LATEST")
        return folder
    except Exception:
        pointer.unlink(missing_ok=True)
        shutil.rmtree(folder, ignore_errors=True)
        raise
