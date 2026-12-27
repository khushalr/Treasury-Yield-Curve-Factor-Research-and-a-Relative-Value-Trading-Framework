"""Non-callable, fixed-rate corporate bullets. Spread and default models are alternatives."""
from dataclasses import replace
from datetime import date
import math

from src.research.cash_treasury import TreasuryNote, coupon_schedule, _shift_months
from .curves import Curve
from .pricing import BondPV
from .risk import shocked_dirty


def _days_30e(start: date, end: date) -> int:
    return ((end.year - start.year) * 360 + (end.month - start.month) * 30
            + min(30, end.day) - min(30, start.day))


def corporate_bond(curve: Curve, issued: date, maturity: date, coupon: float,
                   face: float, day_count: str) -> BondPV:
    note = TreasuryNote("corporate", issued, maturity, coupon, "semiannual")
    bond = BondPV.build(note, curve, face)
    if day_count == "act-act":
        return bond
    if day_count != "30e-360":
        raise ValueError("Expected act-act or 30e-360.")
    payments, _, _ = coupon_schedule(note, curve.as_of)
    # Use the same maturity-anchored schedule as the Treasury calculator.
    previous = _shift_months(maturity, -6 * len(payments))
    return replace(bond, accrued=coupon * _days_30e(previous, curve.as_of) / 360)


def solve_z(bond: BondPV, clean: float) -> float:
    """Invert a quoted clean price by monotone bisection in continuous bp."""
    if not math.isfinite(clean) or clean <= 0:
        raise ValueError("Clean price must be finite and positive.")
    target = clean + bond.accrued
    lo, hi = -10000., 10000.
    if not shocked_dirty(bond, lo) >= target >= shocked_dirty(bond, hi):
        raise ValueError("Price implies Z-spread outside +/-10000 bp.")
    for _ in range(70):
        mid = (lo + hi) / 2
        if shocked_dirty(bond, mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def credit_report(bond: BondPV, curve: Curve, *, spread_bp=None, clean=None,
                  hazard_pct=None, recovery_pct=None) -> dict:
    if sum(v is not None for v in (spread_bp, clean, hazard_pct)) != 1:
        raise ValueError("Specify exactly one of Z-spread, market clean price or hazard.")
    if hazard_pct is None and recovery_pct is not None:
        raise ValueError("Recovery applies only to the hazard model.")
    result = {"treasury_clean_per_100": bond.clean, "face_usd": bond.face,
              "maturity": str(bond.note.maturity_date), "coupon_pct": bond.note.coupon_percent}
    if hazard_pct is None:
        z = solve_z(bond, clean) if clean is not None else spread_bp
        if not -10000 <= z <= 10000:
            raise ValueError("Unsupported Z-spread.")
        dirty = shocked_dirty(bond, z)
        spread_dv01 = (shocked_dirty(bond, z-1) - shocked_dirty(bond, z+1)) / 2
        result.update(model="constant_z_spread", z_spread_bp=z,
                      spread_dv01_usd=bond.usd(spread_dv01))
    else:
        if (not math.isfinite(hazard_pct) or hazard_pct < 0 or recovery_pct is None
                or not 0 <= recovery_pct <= 100):
            raise ValueError("Use nonnegative annual hazard and explicit 0–100 recovery percentage.")
        if curve.as_of != bond.day:
            raise ValueError("Mismatched valuation dates.")
        dirty, previous = 0., 1.
        for t, pv in zip(bond.times, bond.present_values):
            survival = math.exp(-hazard_pct / 100 * t)
            # Defaults within an interval recover a fraction of par on its end date.
            dirty += pv * survival + recovery_pct * (previous - survival) * math.exp(-curve.zero(t)*t)
            previous = survival
        result.update(model="flat_hazard", hazard_pct=hazard_pct, recovery_pct=recovery_pct,
                      cumulative_model_default_probability=1-previous)
    result.update(clean_per_100=dirty-bond.accrued, accrued_per_100=bond.accrued,
                  dirty_per_100=dirty, clean_usd=bond.usd(dirty-bond.accrued),
                  accrued_usd=bond.usd(bond.accrued), dirty_usd=bond.usd(dirty))
    return result
