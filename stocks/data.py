"""Load raw CSVs and build daily return series on one trading calendar."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .costs import WITHHOLDING

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

# Market -> list of (ticker, used_until) pieces, oldest first. used_until=None means to the end.
SOURCES = {
    "SP500": [("VFINX", "1993-01-29"), ("SPY", None)],
    "NONUS": [("VGTSX", None)],
    "BONDS": [("VBMFX", None)],
    "NDX": [("QQQ", None)],
    "EFA": [("EFA", None)],
}


def _load(ticker: str) -> pd.DataFrame:
    df = pd.read_csv(RAW / f"{ticker}.csv", parse_dates=["date"])
    return df.set_index("date").sort_index()


def _returns(df: pd.DataFrame) -> pd.DataFrame:
    prev = df["close"].shift(1)
    div = df["dividend"] + df["capgain"]
    return pd.DataFrame(
        {
            "price": df["close"] / prev - 1,
            "gross": (df["close"] + div) / prev - 1,
            # cap-gain distributions are not withheld for non-residents; dividends are
            "net": (df["close"] + df["dividend"] * (1 - WITHHOLDING) + df["capgain"]) / prev - 1,
        }
    ).iloc[1:]


def market_returns(market: str) -> pd.DataFrame:
    pieces = []
    start = None
    for ticker, until in SOURCES[market]:
        r = _returns(_load(ticker))
        if start is not None:
            r = r[r.index > start]
        if until is not None:
            r = r[r.index <= pd.Timestamp(until)]
        pieces.append(r)
        start = pd.Timestamp(until) if until else None
    return pd.concat(pieces).sort_index()


def tbill_daily() -> pd.Series:
    df = pd.read_csv(RAW / "DTB3.csv", parse_dates=["date"]).set_index("date")["rate"]
    return df / 100.0 / 252.0  # simple daily accrual from the annual rate


def load_all() -> tuple[pd.DatetimeIndex, dict[str, pd.DataFrame], pd.Series]:
    """Calendar = S&P 500 trading days. Other markets are aligned to it by
    compounding their own returns between calendar days (missing days = 0)."""
    sp = market_returns("SP500")
    cal = sp.index
    out = {"SP500": sp}
    for m in SOURCES:
        if m == "SP500":
            continue
        r = market_returns(m)
        idx = (1 + r).cumprod()
        idx = idx.reindex(cal.union(idx.index)).ffill().reindex(cal)
        aligned = idx / idx.shift(1) - 1
        first = r.index[0]
        aligned = aligned[aligned.index > first]
        out[m] = aligned.dropna()
    tb = tbill_daily().reindex(cal, method="ffill").fillna(0.0)
    return cal, out, tb
