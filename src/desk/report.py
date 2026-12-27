"""Compile a portable, network-independent research dashboard."""
from datetime import date
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from sklearn.decomposition import PCA

from src.valuation.curves import KEYS, PARAMS, load_table, curve_on
from src.valuation.pricing import treasury_catalog
from src.valuation.scan import scan
from .feeds import FIELDS

HERE = Path(__file__).parent


def factors(changes):
    model = PCA(n_components=3, svd_solver="full").fit(changes)
    vectors = []
    for v, variance in zip(model.components_, model.explained_variance_):
        move = v * np.sign(v[np.argmax(abs(v))]) * np.sqrt(variance)
        vectors.append(move.round(8).tolist())
    return {"moves": vectors, "shares": model.explained_variance_ratio_.round(8).tolist()}


def series(table, source):
    """Last 252 selectable sessions, 252 comparisons and prior-only PCA warm-up."""
    if source == "fed":
        table = table.dropna(subset=list(PARAMS))
    table = table.tail(757)
    rows = []
    for stamp in table.index:
        day = stamp.date()
        curve = curve_on(table, day, source)
        row = table.loc[stamp]
        zero = [curve.zero(t)*100 for t in (.5, *KEYS)]
        entry = {"day": str(day), "zero": zero}
        if source == "cmt":
            entry.update(par=[float(row[k]) for k in FIELDS], log=list(curve.log_discounts))
        else:
            entry["params"] = [float(row[k]) for k in PARAMS]
        rows.append(entry)
    changes = np.diff(np.array([v["zero"][1:] for v in rows]), axis=0) * 100
    for i in range(max(253, len(rows)-252), len(rows)):
        window = changes[i-253:i-1]
        if np.linalg.matrix_rank(window-window.mean(axis=0)) >= 3:
            rows[i]["pca"] = factors(window)
    return rows[-504:]


def dataset(folder):
    meta = json.loads((folder / "manifest.json").read_text())
    result = {"meta": meta}
    for source in ("fed", "cmt"):
        table = load_table(folder / f"{source}.csv", source)
        result[source] = series(table, source)
        if result[source][-1]["day"] != meta["dates"][source]:
            raise ValueError("Snapshot manifest mismatch.")
    day = date.fromisoformat(meta["dates"]["cmt"])
    notes = treasury_catalog(folder / "notes.json", day)
    records = json.loads((folder / "notes.json").read_text())["records"]
    # Keep matured notes for historical sessions. Never use a term before issue.
    pool = {}
    for r in sorted(records, key=lambda x: x["issue_date"], reverse=True):
        if r["auction_date"] <= r["issue_date"] <= str(day):
            pool[r["cusip"]] = [r["issue_date"], r["maturity_date"], float(r["int_rate"])]
    result["notes"] = pool
    result["quotes"] = []
    if meta.get("quotes"):
        result["quotes"] = scan(notes, curve_on(table, day, "cmt"), folder / "quotes.csv")
    fixtures = Path("examples/bonds")
    demo_day = date(2026, 10, 23)
    if (fixtures / "auctions.json").exists() and str(demo_day) in table.index:
        result["demo"] = scan(treasury_catalog(fixtures / "auctions.json", demo_day),
                              curve_on(table, demo_day, "cmt"), fixtures / "quotes.csv")
    return result


def build(folder, target):
    payload = json.dumps(dataset(folder), allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    html = (HERE / "index.html").read_text(encoding="utf-8")
    for name in ("desk.css", "desk.js"):
        html = html.replace("/*"+name+"*/", (HERE / name).read_text(encoding="utf-8"))
    html = html.replace("/*DATA*/", payload)
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=target.parent, encoding="utf-8", delete=False) as out:
        out.write(html)
    os.replace(out.name, target)
