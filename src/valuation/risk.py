"""Full repricing with shocks to continuously compounded zero rates."""
import math

import numpy as np

from src.research.cash_treasury import bond_dv01_per_100, coupon_schedule, ytm_from_clean
from .curves import KEYS
from .pricing import BondPV


def shocked_dirty(bond: BondPV, shift_bp) -> float:
    """Scalar parallel move or one shift per key. Flat endpoint shifts."""
    shift = np.asarray(shift_bp, dtype=float)
    if shift.shape not in [(), (len(KEYS),)] or not np.isfinite(shift).all():
        raise ValueError("Supply one finite shift or one per key.")
    if shift.ndim:
        shift = np.interp(bond.times, KEYS, shift)
    values = np.asarray(bond.present_values)
    with np.errstate(over="raise", invalid="raise"):
        return float(values @ np.exp(-np.asarray(bond.times) * shift * 1e-4))


def risk(bond: BondPV) -> dict:
    """Separate street-yield measures from continuous spot-curve sensitivities."""
    h = .0001
    down, up = shocked_dirty(bond, -1), shocked_dirty(bond, 1)
    key_durations = {}
    for year, unit in zip(KEYS, np.eye(len(KEYS))):
        delta = shocked_dirty(bond, -unit) - shocked_dirty(bond, unit)
        key_durations[f"{year}Y"] = delta / (2 * bond.dirty * h)
    ytm = ytm_from_clean(bond.note, bond.day, bond.clean)
    payments, _, first = coupon_schedule(bond.note, bond.day)
    base = 1 + ytm / 200
    macaulay = sum((i + first) / 2 * cash / base ** (i + first)
                   for i, (_, cash) in enumerate(payments)) / bond.dirty
    return {
        "macaulay_years": macaulay, "modified_years": macaulay / base,
        "ytm_dv01_usd": bond.usd(bond_dv01_per_100(bond.note, bond.day, ytm)),
        "curve_dv01_usd": bond.usd((down - up) / 2),
        "effective_duration_years": (down - up) / (2 * bond.dirty * h),
        "curve_convexity_years2": (down + up - 2 * bond.dirty) / (bond.dirty * h**2),
        "key_rate_duration_years": key_durations,
    }
