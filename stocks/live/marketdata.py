"""Daily bars: date, close, dividend. Two sources with the same shape."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent.parent / "data" / "raw"


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[["close", "dividend"]].copy()
    df = df[df["close"] > 0].dropna(subset=["close"])
    df["dividend"] = df["dividend"].fillna(0.0)
    return df[~df.index.duplicated()].sort_index()


class CsvSource:
    """Offline bars from data/raw (used for replay and tests)."""

    def __init__(self, raw_dir: Path = RAW):
        self.raw_dir = raw_dir

    def bars(self, ticker: str) -> pd.DataFrame:
        df = pd.read_csv(self.raw_dir / f"{ticker}.csv", parse_dates=["date"]).set_index("date")
        return _clean(df)


def drop_unfinished(df: pd.DataFrame, now_utc: pd.Timestamp | None = None) -> pd.DataFrame:
    """Remove today's bar while the New York session is still open (before
    16:15 New York time), so an intraday price is never used as a close."""
    now = (now_utc or pd.Timestamp.now(tz="UTC")).tz_convert("America/New_York")
    if now.hour * 60 + now.minute < 16 * 60 + 15:
        df = df[df.index < pd.Timestamp(now.date())]
    return df


class YahooSource:
    """Recent bars from Yahoo Finance (unofficial; personal use)."""

    def bars(self, ticker: str) -> pd.DataFrame:
        return drop_unfinished(self._bars(ticker))

    def _bars(self, ticker: str) -> pd.DataFrame:
        import yfinance as yf

        hist = yf.Ticker(ticker).history(period="2y", auto_adjust=False, actions=True)
        if hist is None or hist.empty:
            raise RuntimeError(f"no data for {ticker}")
        df = pd.DataFrame(
            {"close": hist["Close"].to_numpy(), "dividend": hist["Dividends"].to_numpy()},
            index=pd.to_datetime(hist.index).tz_localize(None).normalize(),
        )
        df.index.name = "date"
        return _clean(df)
