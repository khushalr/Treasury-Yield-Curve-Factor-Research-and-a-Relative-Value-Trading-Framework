"""Instantaneous curve stresses, with optional historical PCA shocks."""
import math

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from .curves import KEYS, curve_on
from .pricing import BondPV
from .risk import shocked_dirty


def historical_moves(table, source, day, window):
    """Use only observations strictly before day. Return +/-1 sample SD in bp."""
    if window < 4:
        raise ValueError("PCA needs at least four changes.")
    past = table.loc[table.index < pd.Timestamp(day)]
    if source == "fed":
        past = past.dropna(subset=["BETA0", "BETA1", "BETA2", "BETA3", "TAU1"])
    past = past.tail(window + 1)
    if len(past) != window + 1:
        raise ValueError("Insufficient prior observations for PCA. Reduce --window or use --no-pca.")
    levels = []
    for stamp in past.index:
        curve = curve_on(past, stamp.date(), source)
        levels.append([curve.zero(t) for t in KEYS])
    changes = np.diff(levels, axis=0) * 10000
    if not np.isfinite(changes).all() or np.linalg.matrix_rank(changes-changes.mean(axis=0)) < 3:
        raise ValueError("Need three independent PCA factors.")
    model = PCA(n_components=3, svd_solver="full").fit(changes)
    moves = {}
    for i, (vector, variance) in enumerate(zip(model.components_, model.explained_variance_), 1):
        # Orient largest absolute loading positively for reproducible names.
        sign = np.sign(vector[np.argmax(abs(vector))])
        shock = vector * sign * math.sqrt(variance)
        moves[f"PC{i}_plus_1sd"] = shock
        moves[f"PC{i}_minus_1sd"] = -shock
    meta = {"first_level_date": str(past.index[0].date()), "last_level_date": str(past.index[-1].date()),
            "changes": window, "variance_fraction": model.explained_variance_ratio_.tolist()}
    return moves, meta


def scenarios(bond: BondPV, table, source, bp=25., window=252):
    if not math.isfinite(bp) or not 0 < bp <= 10000:
        raise ValueError("Shock size must be positive and at most 10000 bp.")
    level = np.full(len(KEYS), float(bp))
    slope = np.interp(KEYS, [1, 7, 30], [-bp, 0, bp])
    shocks = {"parallel_up": level, "parallel_down": -level,
              "steepener": slope, "flattener": -slope}
    result = {}
    if window is not None:
        moves, result["pca"] = historical_moves(table, source, bond.day, window)
        shocks.update(moves)
    rows = {}
    for name, shift in shocks.items():
        dirty = shocked_dirty(bond, shift)
        rows[name] = {"zero_shift_bp": dict(zip(map(str, KEYS), shift.tolist())),
                      "clean_per_100": dirty - bond.accrued,
                      "change_usd": bond.usd(dirty - bond.dirty)}
    result["scenarios"] = rows
    return result
