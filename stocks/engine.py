"""Daily simulation of a 100 USD account holding one market or cash.

`pos` is a Series on the trading calendar: the market held for that day's
return (close of the previous day to close of this day), "CASH", or None
before the rule has enough history. A change between day t-1 and day t means
the trade happened at the close of day t-1, so its costs hit before day t's
return. The invested part is kept at a constant fraction of the account
(see costs.invested_fraction); the rest is uninvested cash.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .costs import CostCase

CASH = "CASH"


@dataclass
class Result:
    equity: pd.Series
    trade_returns: list[float] = field(default_factory=list)
    orders: int = 0

    @property
    def years(self) -> float:
        return (self.equity.index[-1] - self.equity.index[0]).days / 365.25

    @property
    def cagr(self) -> float:
        total = self.equity.iloc[-1] / self.equity.iloc[0]
        return total ** (1 / self.years) - 1 if self.years > 0 else 0.0

    @property
    def max_drawdown(self) -> float:
        eq = self.equity
        return float((eq / eq.cummax() - 1).min())

    @property
    def mar(self) -> float:
        dd = abs(self.max_drawdown)
        return self.cagr / dd if dd > 0 else float("inf")


def simulate(
    pos: pd.Series,
    rets: dict[str, pd.DataFrame],
    case: CostCase,
    cash_rate: pd.Series | None = None,
    start: pd.Timestamp | None = None,
    end: pd.Timestamp | None = None,
) -> Result:
    pos = pos.dropna()
    if start is not None:
        pos = pos[pos.index >= start]
    if end is not None:
        pos = pos[pos.index <= end]
    if pos.empty:
        raise ValueError("empty window")

    weights: dict[str, float] = {}
    for m in set(pos) - {CASH}:
        w = case.invested_fraction(m)
        if w is None:
            raise ValueError(f"{m} cannot be bought under {case.name}")
        weights[m] = w

    dates = pos.index
    values = np.empty(len(dates))
    equity = 1.0
    prev = CASH  # the window starts in cash, so the first holding pays its buy cost
    orders = 0
    trades: list[float] = []
    entry_equity = None
    for i, (day, held) in enumerate(pos.items()):
        if held != prev:
            if prev != CASH:
                equity *= 1 - case.order_cost(weights[prev])
                orders += 1
                trades.append(equity / entry_equity - 1)
            if held != CASH:
                entry_equity = equity
                equity *= 1 - case.order_cost(weights[held])
                orders += 1
            prev = held
        cash_r = float(cash_rate.get(day, 0.0)) if cash_rate is not None else 0.0
        if held == CASH:
            r = cash_r
        else:
            mr = rets[held]["net"].get(day, np.nan)
            if np.isnan(mr):
                raise ValueError(f"no {held} return on {day.date()}")
            w = weights[held]
            r = w * mr + (1 - w) * 0.0  # uninvested remainder earns nothing at a tiny account
        equity *= 1 + r
        values[i] = equity
    if prev != CASH and entry_equity is not None:
        trades.append(equity / entry_equity - 1)  # open trade marked at the end
    return Result(pd.Series(values, index=dates), trades, orders)
