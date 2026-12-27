"""Cross-sectional comparison of independent Treasury quotes to a dated curve."""
from pathlib import Path

from src.research.cash_treasury import bond_dv01_per_100, read_quotes, ytm_from_clean
from .curves import Curve
from .pricing import BondPV


def scan(notes, curve: Curve, path: Path) -> list[dict]:
    quotes = read_quotes(path, curve.as_of)
    if not quotes:
        raise ValueError("No bid/ask observations.")
    unmatched = quotes.keys() - notes.keys()
    if unmatched:
        raise ValueError(f"Missing security terms for {sorted(unmatched)}.")
    rows = []
    for key, quote in quotes.items():
        note = notes[key]
        model = BondPV.build(note, curve)
        ytm = ytm_from_clean(note, curve.as_of, quote.mid_clean)
        dv01 = bond_dv01_per_100(note, curve.as_of, ytm)
        residual = model.clean - quote.mid_clean
        # A positive gap means the quoted security is cheaper than the model.
        excess = model.clean - min(quote.ask_clean, max(quote.bid_clean, model.clean))
        rows.append({
            "cusip": key, "source": quote.source, "maturity": str(note.maturity_date),
            "bid_clean": quote.bid_clean, "ask_clean": quote.ask_clean,
            "mid_clean": quote.mid_clean, "model_clean": model.clean,
            "residual_per_100": residual, "residual_bp_dv01": residual / dv01,
            "outside_spread_bp_dv01": excess / dv01, "mid_ytm_pct": ytm,
            "relative_to_model": "cheap" if excess > 0 else "rich" if excess < 0 else "inside spread",
        })
    return sorted(rows, key=lambda x: (-abs(x["residual_bp_dv01"]), x["cusip"]))
