"""Strategy A decision, computed exactly as in the back-test
(stocks.candidates.trend_filter): at a month-end close, hold the S&P 500 if
its total-return level is above the average of the last `months` month-end
levels (including this one), otherwise cash."""
from __future__ import annotations

import pandas as pd


def total_return_level(bars: pd.DataFrame) -> pd.Series:
    prev = bars["close"].shift(1)
    r = (bars["close"] + bars["dividend"]) / prev - 1
    return (1 + r.fillna(0.0)).cumprod()


def month_end_levels(level: pd.Series, through: pd.Timestamp) -> pd.Series:
    """Levels at the last bar of each completed month up to `through`."""
    lv = level[level.index <= through]
    return lv.groupby([lv.index.year, lv.index.month]).tail(1)


def decide(level: pd.Series, month_end: pd.Timestamp, months: int) -> bool | None:
    """True = hold, False = cash, None = not enough history."""
    me = month_end_levels(level, month_end)
    if len(me) < months or me.index[-1] != month_end:
        return None
    window = me.iloc[-months:]
    return bool(window.iloc[-1] > window.mean())
