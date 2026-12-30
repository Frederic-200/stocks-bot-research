"""Candidate rules A, B, C and buy-and-hold. Each returns a daily `pos` Series.

Monthly rules decide at a month-end close and trade at the NEXT trading day's
close, so the new holding earns returns from the day after that.
"""
from __future__ import annotations

import pandas as pd

from .engine import CASH

PUBLISHED = {"A": "2007", "B": "2012", "C": "2008", "AV": "2017", "D": "1994"}
MAIN_SETTING = {"A": 10, "B": 12, "C": 3, "AV": 0.5, "D": 200}
SETTINGS = {"A": (8, 10, 12), "B": (6, 9, 12), "C": (2, 3, 4), "AV": (0.4, 0.5, 0.6), "D": (150, 200, 250)}
ROUNDS = {1: ("A", "B", "C"), 2: ("AV",), 3: ("D",)}
D_BAND = 0.01

VOL_WARMUP_MONTHS = 60
VOL_MIN_DAYS = 10


def _gross_index(rets: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.Series:
    return (1 + rets["gross"]).cumprod().reindex(cal)


def _month_ends(cal: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(cal, index=cal)
    return pd.DatetimeIndex(s.groupby([cal.year, cal.month]).max().values)


def _expand(decisions: dict[pd.Timestamp, str], cal: pd.DatetimeIndex) -> pd.Series:
    pos = pd.Series([None] * len(cal), index=cal, dtype=object)
    loc = {d: i for i, d in enumerate(cal)}
    for d in sorted(decisions):
        i = loc[d] + 2  # trade at close of the next day, hold from the day after
        if i < len(cal):
            pos.iloc[i:] = decisions[d]
    return pos


def buy_and_hold(market: str, cal: pd.DatetimeIndex, start: pd.Timestamp) -> pd.Series:
    pos = pd.Series([None] * len(cal), index=cal, dtype=object)
    pos[pos.index >= start] = market
    return pos


def trend_filter(cal, rets, months: int, market: str = "SP500") -> pd.Series:
    """A: hold `market` while its month-end level is above its `months`-month average."""
    idx = _gross_index(rets[market], cal)
    me = [d for d in _month_ends(cal) if pd.notna(idx.get(d))]
    levels = idx.loc[me]
    decisions = {}
    for j in range(months - 1, len(me)):
        avg = levels.iloc[j - months + 1 : j + 1].mean()
        decisions[me[j]] = market if levels.iloc[j] > avg else CASH
    return _expand(decisions, cal)


def dual_momentum(cal, rets, tbill: pd.Series, months: int, us: str = "SP500", nonus: str = "NONUS") -> pd.Series:
    """B: hold the stronger of `us`/`nonus` over `months` if it beat T-bills, else bonds."""
    iu, ino = _gross_index(rets[us], cal), _gross_index(rets[nonus], cal)
    ib = _gross_index(rets["BONDS"], cal)
    it = (1 + tbill).cumprod()
    me = [d for d in _month_ends(cal) if pd.notna(iu.get(d)) and pd.notna(ino.get(d)) and pd.notna(ib.get(d))]
    decisions = {}
    for j in range(months, len(me)):
        a, b = me[j - months], me[j]
        ru, rn, rt = iu[b] / iu[a] - 1, ino[b] / ino[a] - 1, it[b] / it[a] - 1
        best, rbest = (us, ru) if ru >= rn else (nonus, rn)
        decisions[b] = best if rbest > rt else "BONDS"
    return _expand(decisions, cal)


def turn_of_month(cal, rets, days_after: int, market: str = "SP500") -> pd.Series:
    """C: hold `market` for the last trading day of each month and the first
    `days_after` trading days of the next (bought at the close of the day
    before the last trading day; the calendar is known in advance, so no
    look-ahead)."""
    have = rets[market].index
    pos = pd.Series([None] * len(cal), index=cal, dtype=object)
    first = have[0]
    valid = cal >= first
    me = _month_ends(cal)
    loc = {d: i for i, d in enumerate(cal)}
    start_i = None
    for d in me:
        i = loc[d]
        if cal[i] < first or i + days_after >= len(cal):
            continue
        if start_i is None:
            start_i = i
        for k in range(i, i + days_after + 1):
            pos.iloc[k] = market
    if start_i is None:
        return pos
    window = (pos.index >= cal[start_i]) & valid
    pos[window & pos.isna()] = CASH
    return pos


def monthly_vol_ok(rets: pd.DataFrame, threshold: float) -> dict[pd.Timestamp, bool]:
    """Round 2 volatility exit (Moreira and Muir 2017), real-time version.

    For each month: RV = variance of that month's daily gross returns; the
    paper's weight is w = c / RV with c = sqrt(mean(RV) / mean(1/RV)), here
    computed from months up to and including this one only. Returns
    {last trading day of month: w >= threshold}, starting once
    VOL_WARMUP_MONTHS valid months exist. Months with fewer than
    VOL_MIN_DAYS returns, and the partial first month, are skipped.
    """
    g = rets["gross"].dropna()
    first_month = (g.index[0].year, g.index[0].month)
    out: dict[pd.Timestamp, bool] = {}
    rvs: list[float] = []
    for (y, mo), chunk in g.groupby([g.index.year, g.index.month]):
        if (y, mo) == first_month or len(chunk) < VOL_MIN_DAYS:
            continue
        rv = float(chunk.var(ddof=1))
        rvs.append(rv)
        if len(rvs) < VOL_WARMUP_MONTHS:
            continue
        if rv <= 0:
            out[chunk.index[-1]] = True
            continue
        positive = [x for x in rvs if x > 0]
        c = (sum(positive) / len(positive) / (sum(1 / x for x in positive) / len(positive))) ** 0.5
        out[chunk.index[-1]] = c / rv >= threshold
    return out


def trend_vol(cal, rets, threshold: float, months: int = 10, market: str = "SP500") -> pd.Series:
    """AV: A's trend rule AND the volatility exit; cash if either says out."""
    idx = _gross_index(rets[market], cal)
    me = [d for d in _month_ends(cal) if pd.notna(idx.get(d))]
    levels = idx.loc[me]
    vol = monthly_vol_ok(rets[market], threshold)
    decisions = {}
    for j in range(months - 1, len(me)):
        d = me[j]
        if d not in vol:
            continue
        trend_in = levels.iloc[j] > levels.iloc[j - months + 1 : j + 1].mean()
        decisions[d] = market if (trend_in and vol[d]) else CASH
    return _expand(decisions, cal)


def daily_trend(cal, rets, days: int, band: float = D_BAND, market: str = "SP500") -> pd.Series:
    """D (round 3): daily 200-day average rule with a 1% band (Brock,
    Lakonishok and LeBaron 1992; Siegel 1994), on the price index.

    Signal at the close of day t, trade at the close of t+1, held from t+2.
    Starts in cash. For markets aligned to the S&P calendar, days the market
    did not trade (filler days with an exactly zero price and gross change)
    are left out of the average; the S&P 500 calendar has no filler days.
    """
    r = rets[market]
    traded = r if market == "SP500" else r[~((r["price"] == 0) & (r["gross"] == 0))]
    level = (1 + traded["price"]).cumprod()
    avg = level.rolling(days, min_periods=days).mean()
    loc = {d: i for i, d in enumerate(cal)}
    pos = pd.Series([None] * len(cal), index=cal, dtype=object)
    state = CASH
    started = False
    for d, lv in level.items():
        a = avg[d]
        if pd.isna(a):
            continue
        i = loc[d]
        if not started:
            pos.iloc[i:] = CASH  # window starts on the first day the average exists
            started = True
        new = state
        if state == CASH and lv >= (1 + band) * a:
            new = market
        elif state == market and lv <= (1 - band) * a:
            new = CASH
        if new != state:
            state = new
            if i + 2 < len(cal):
                pos.iloc[i + 2 :] = state
    return pos


def build(cand: str, setting, cal, rets, tbill, **kw) -> pd.Series:
    if cand == "A":
        return trend_filter(cal, rets, setting, **kw)
    if cand == "D":
        return daily_trend(cal, rets, setting, **kw)
    if cand == "AV":
        return trend_vol(cal, rets, setting, **kw)
    if cand == "B":
        return dual_momentum(cal, rets, tbill, setting, **kw)
    if cand == "C":
        return turn_of_month(cal, rets, setting, **kw)
    raise KeyError(cand)
