"""The eight checks locked on 2026-11-23 (docs/CANDIDATES.md). Thresholds here
must match that file; change neither after results are seen."""
from __future__ import annotations

import math

import pandas as pd

from .engine import Result

MIN_YEARS = 20
MUST_COVER = pd.Timestamp("2000-01-03")  # window must start before the 2000-02 crash
OTHER_MARKET_RATIO = 0.8
MAX_DRAWDOWN = 0.25
BEST_TRADES_SHARE = 0.05


def check1_long_enough(r: Result) -> bool:
    return r.years >= MIN_YEARS and r.equity.index[0] <= MUST_COVER and r.equity.index[-1] >= pd.Timestamp("2023-01-01")


def beats_hold(r: Result, hold: Result) -> bool:
    """Checks 2, 3, 4, 5: return / worst drop higher than buy-and-hold."""
    return r.mar > hold.mar


def check6_not_lucky(r: Result) -> bool:
    t = sorted(r.trade_returns)
    if not t:
        return False
    drop = math.ceil(BEST_TRADES_SHARE * len(t))
    rest = t[:-drop] if drop < len(t) else []
    total = 1.0
    for x in rest:
        total *= 1 + x
    return total > 1.0


def check7_other_market(r: Result, hold: Result) -> bool:
    if hold.mar <= 0:
        return r.mar >= hold.mar
    return r.mar >= OTHER_MARKET_RATIO * hold.mar


def check8_drawdown(r: Result) -> bool:
    return abs(r.max_drawdown) <= MAX_DRAWDOWN
