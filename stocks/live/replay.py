"""Replay the bot day by day over history and compare with the back-test.

    python -m stocks.live.replay [--start 2006-01-01]

Feeds the real Bot (same code as the daily run) bars up to each day only,
then checks that its in/out decisions equal the back-test positions of
strategy A (stocks.candidates.trend_filter, 10 months). Writes nothing outside
a temporary state folder.
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import pandas as pd

from ..candidates import trend_filter
from ..data import load_all
from ..engine import CASH
from .config import Config
from .marketdata import CsvSource
from .runner import Bot


class UpTo:
    """Wraps a source so the bot only sees bars up to a given day."""

    def __init__(self, source):
        self.cache = {}
        self.source = source
        self.until = None

    def bars(self, ticker):
        if ticker not in self.cache:
            self.cache[ticker] = self.source.bars(ticker)
        df = self.cache[ticker]
        return df[df.index <= self.until]


def replay(start: str = "2006-01-01", end: str | None = None, state_dir: Path | None = None) -> dict:
    src = UpTo(CsvSource())
    tmp = state_dir or Path(tempfile.mkdtemp(prefix="pstocks-replay-"))
    bot = Bot(Config(state_dir=tmp), src)
    days = src.source.bars("SPY").index
    days = days[(days >= pd.Timestamp(start)) & ((days <= pd.Timestamp(end)) if end else True)]
    held = {}
    for d in days:
        src.until = d
        bot.run(today=d.date())
        held[d] = bot.state["holding"]

    cal, rets, _ = load_all()
    pos = trend_filter(cal, rets, 10)
    nxt = pd.Series(cal[1:], index=cal[:-1])
    mismatches = []
    first_decision = None
    for d, h in held.items():
        if d not in nxt.index:
            continue
        expected = pos.get(nxt[d])
        if expected is None:
            continue
        if first_decision is None:
            # the bot starts in cash and acts from its first month boundary
            if d.day > 7 or d.month == days[0].month:
                continue
            first_decision = d
        if (expected != CASH) != h:
            mismatches.append((str(d.date()), h, expected))
    trades = sum(1 for _ in open(tmp / "log.jsonl", encoding="utf-8") if '"event": "trade"' in _)
    return {
        "days": len(held),
        "compared_from": str(first_decision.date()) if first_decision else None,
        "mismatches": mismatches,
        "trades": trades,
        "final_state": bot.state,
        "state_dir": str(tmp),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2006-01-01")
    ap.add_argument("--end", default=None)
    args = ap.parse_args()
    res = replay(args.start, args.end)
    print(f"days replayed: {res['days']}, compared from {res['compared_from']}, trades: {res['trades']}")
    print(f"mismatches with back-test: {len(res['mismatches'])}")
    for m in res["mismatches"][:20]:
        print("  ", m)
    print("final state:", res["final_state"])


if __name__ == "__main__":
    main()
