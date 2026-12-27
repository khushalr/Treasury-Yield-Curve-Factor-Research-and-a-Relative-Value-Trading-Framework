"""Plain fixed-rate bullet bond valuation. Quotes and coupons use points per $100."""
from dataclasses import dataclass
from datetime import date
import json
import math
from pathlib import Path

from src.research.cash_treasury import TreasuryNote, coupon_schedule, ytm_from_clean
from .curves import Curve


def treasury_catalog(path: Path | None, day: date) -> dict[str, TreasuryNote]:
    if path is None:
        # https://www.treasurydirect.gov/instit/annceresult/press/preanre/2023/R_20231211_3.pdf
        sample = TreasuryNote("91282CJJ1", date(2023, 11, 15), date(2033, 11, 15), 4.5, "10-Year")
        return {sample.cusip: sample}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("as_of") != str(day) or not isinstance(data.get("records"), list):
        raise ValueError("Expected an auction catalog dated exactly as of the curve.")
    notes = {}
    for record in data["records"]:
        if not isinstance(record, dict):
            raise ValueError("Invalid auction record.")
        if record.get("security_type") not in ("Note", "Bond"):
            continue
        key = str(record["cusip"]).strip().upper()
        issued = date.fromisoformat(record["issue_date"][:10])
        maturity = date.fromisoformat(record["maturity_date"][:10])
        if issued > day or maturity <= day or date.fromisoformat(record["auction_date"][:10]) > day:
            continue
        coupon = float(record["int_rate"])
        if len(key) != 9 or not key.isalnum() or not 0 < coupon < 100:
            raise ValueError(f"Invalid terms for {key}.")
        existing = notes.get(key)
        if existing:
            if existing.maturity_date != maturity or existing.coupon_percent != coupon:
                raise ValueError(f"Conflicting records for {key}.")
            if existing.issue_date <= issued:
                continue
        notes[key] = TreasuryNote(key, issued, maturity, coupon, str(record.get("security_term", "")))
    return notes


@dataclass(frozen=True)
class BondPV:
    """Cash flow times in years and base discounted payments per $100."""
    note: TreasuryNote
    day: date
    face: float
    accrued: float
    times: tuple[float, ...]
    present_values: tuple[float, ...]

    @classmethod
    def build(cls, note: TreasuryNote, curve: Curve, face: float = 100):
        if not math.isfinite(face) or face <= 0 or not 0 <= note.coupon_percent < 100:
            raise ValueError("Expected positive face and a valid coupon percentage.")
        payments, accrued, _ = coupon_schedule(note, curve.as_of)
        times = tuple((d - curve.as_of).days / 365.25 for d, _ in payments)
        values = tuple(amount * math.exp(-curve.zero(t) * t)
                       for t, (_, amount) in zip(times, payments))
        if not math.isfinite(sum(values)) or sum(values) <= accrued:
            raise ValueError("Invalid discounted price.")
        return cls(note, curve.as_of, face, accrued, times, values)

    @property
    def dirty(self) -> float:
        return math.fsum(self.present_values)

    @property
    def clean(self) -> float:
        return self.dirty - self.accrued

    def usd(self, per_100: float) -> float:
        return per_100 * self.face / 100

    def summary(self) -> dict:
        return {
            "cusip": self.note.cusip, "maturity": str(self.note.maturity_date),
            "coupon_pct": self.note.coupon_percent, "face_usd": self.face,
            "clean_per_100": self.clean, "accrued_per_100": self.accrued,
            "dirty_per_100": self.dirty, "clean_usd": self.usd(self.clean),
            "accrued_usd": self.usd(self.accrued), "dirty_usd": self.usd(self.dirty),
            "implied_ytm_pct": ytm_from_clean(self.note, self.day, self.clean),
        }
