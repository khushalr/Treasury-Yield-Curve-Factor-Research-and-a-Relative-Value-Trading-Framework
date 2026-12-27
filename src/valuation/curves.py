"""Dated continuous zero curves. All public rate outputs are decimal fractions."""
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd

from src.data.fed_curve_loader import load_fed_table

KEYS = (1, 2, 3, 5, 7, 10, 20, 30)
PARAMS = ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")


class Curve(Protocol):
    as_of: date

    def zero(self, years: float) -> float: ...


def _check_time(years: float) -> None:
    if not 0 <= years <= 30.01:  # allow leap days on a 30-year regular bond
        raise ValueError("Maturity outside the 0–30 year model range.")


def _level(x: float) -> float:
    return -math.expm1(-x) / x if x else 1.0


@dataclass(frozen=True)
class Svensson:
    as_of: date
    b0: float
    b1: float
    b2: float
    b3: float
    tau1: float
    tau2: float

    def __post_init__(self):
        params = (self.b0, self.b1, self.b2, self.b3, self.tau1)
        if not all(math.isfinite(x) and x != -999.99 for x in params) or self.tau1 <= 0:
            raise ValueError("Invalid Fed parameters.")
        # Early Nelson–Siegel observations have BETA3=0 and TAU2=-999.99.
        if self.b3 and not (math.isfinite(self.tau2) and self.tau2 > 0):
            raise ValueError("Invalid TAU2 for nonzero BETA3.")

    def zero(self, years: float) -> float:
        """GSW equation 22. Betas are in percentage points, taus in years."""
        _check_time(years)
        x = years / self.tau1
        level = _level(x)
        rate = self.b0 + self.b1 * level + self.b2 * (level - math.exp(-x))
        if self.b3:
            y = years / self.tau2
            rate += self.b3 * (_level(y) - math.exp(-y))
        return rate / 100


@dataclass(frozen=True)
class Bootstrap:
    as_of: date
    log_discounts: tuple[float, ...]

    def zero(self, years: float) -> float:
        _check_time(years)
        if years <= .5:
            return -2 * self.log_discounts[0]
        if years >= 30:
            return -self.log_discounts[-1] / 30
        return -float(np.interp(years * 2, range(1, 61), self.log_discounts)) / years


def bootstrap(day: date, row: pd.Series) -> Bootstrap:
    """Approximate semiannual par bootstrap from Treasury's sparse CMT grid."""
    labels = ["6 Mo", *(f"{k} Yr" for k in KEYS)]
    if any(label not in row for label in labels):
        raise ValueError(f"Expected Treasury CSV columns {labels}.")
    quotes = row[labels].to_numpy(dtype=float)
    if not np.isfinite(quotes).all() or (quotes <= -100).any():
        raise ValueError("Missing or invalid CMT yields.")
    discounts = []
    for c in np.interp(np.arange(1, 61) / 2, (.5, *KEYS), quotes) / 200:
        discount = (1 - c * sum(discounts)) / (1 + c)
        if not math.isfinite(discount) or discount <= 0:
            raise ValueError("Invalid bootstrapped discount factor.")
        discounts.append(float(discount))
    return Bootstrap(day, tuple(map(math.log, discounts)))


def load_table(path: Path, source: str) -> pd.DataFrame:
    if source == "fed":
        return load_fed_table(path)
    if source != "cmt":
        raise ValueError("Expected fed or cmt.")
    table = pd.read_csv(path, encoding="utf-8-sig", dtype={"Date": str})
    if "Date" not in table:
        raise ValueError("Missing Date column.")
    dates = table.pop("Date")
    fmt = "%Y-%m-%d" if dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all() else "%m/%d/%Y"
    table.index = pd.to_datetime(dates, format=fmt)
    if table.index.has_duplicates or table.index.hasnans:
        raise ValueError("Duplicate or missing CMT date.")
    return table.sort_index()


def curve_on(table: pd.DataFrame, day: date, source: str) -> Curve:
    key = pd.Timestamp(day)
    if key not in table.index:
        raise ValueError(f"No curve on {day}. Use an exact observation date.")
    row = table.loc[key]
    if source == "cmt":
        return bootstrap(day, row)
    if source != "fed" or any(k not in row for k in PARAMS):
        raise ValueError("Expected a Fed CSV with BETA0–3 and TAU1–2.")
    return Svensson(day, *(float(row[k]) for k in PARAMS))
