"""Download the research data once and keep it offline.

Usage: python -m stocks.fetch [--refresh]

Writes data/raw/<TICKER>.csv (date, close, dividend, capgain) and
data/raw/DTB3.csv (date, rate in percent), plus data/raw/manifest.json.
Close is split-adjusted but NOT dividend-adjusted; dividends are kept apart
so US withholding can be applied to them.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

# Long-history stand-ins (mutual funds) and the ETFs used from their start.
TICKERS = {
    "VFINX": "S&P 500 index fund (stand-in, 1976-)",
    "SPY": "S&P 500 ETF (1993-)",
    "VGTSX": "Total international stock index fund (stand-in, 1996-)",
    "EFA": "Developed non-US stocks ETF (2001-)",
    "VBMFX": "Total US bond index fund (stand-in, 1986-)",
    "AGG": "US aggregate bond ETF (2003-)",
    "QQQ": "Nasdaq-100 ETF (1999-)",
    # Cheap ETFs a 100 USD account could buy whole shares of (price checked).
    "SPYM": "S&P 500 low-price ETF (formerly SPLG)",
    "SPLG": "S&P 500 low-price ETF (old ticker)",
    "IEFA": "Developed non-US stocks low-price ETF",
    "QQQM": "Nasdaq-100 ETF, lower price class",
}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch_ticker(ticker: str) -> pd.DataFrame | None:
    import yfinance as yf

    for attempt in range(4):
        try:
            hist = yf.Ticker(ticker).history(period="max", auto_adjust=False, actions=True)
            break
        except Exception as exc:  # network or rate limit
            print(f"  {ticker}: attempt {attempt + 1} failed: {exc}")
            time.sleep(10 * (attempt + 1))
    else:
        return None
    if hist is None or hist.empty:
        return None
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(hist.index).tz_localize(None).normalize(),
            "close": hist["Close"].to_numpy(),
            "dividend": hist.get("Dividends", pd.Series(0.0, index=hist.index)).to_numpy(),
            "capgain": hist.get("Capital Gains", pd.Series(0.0, index=hist.index)).fillna(0).to_numpy(),
        }
    )
    out = out.dropna(subset=["close"])
    out = out[out["close"] > 0]
    return out.drop_duplicates("date").sort_values("date").reset_index(drop=True)


def fetch_fred() -> tuple[pd.DataFrame, str]:
    """FRED DTB3; falls back to Yahoo's ^IRX (13-week T-bill yield) if FRED fails."""
    req = urllib.request.Request(FRED_URL, headers={"User-Agent": "research-script"})
    text = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                text = resp.read().decode("utf-8")
            break
        except Exception as exc:
            print(f"  FRED: attempt {attempt + 1} failed: {exc}")
            time.sleep(10)
    if text is None:
        import yfinance as yf

        hist = yf.Ticker("^IRX").history(period="max", auto_adjust=False)
        df = pd.DataFrame(
            {"date": pd.to_datetime(hist.index).tz_localize(None).normalize(), "rate": hist["Close"].to_numpy()}
        )
        return df.dropna().reset_index(drop=True), "Yahoo ^IRX (FRED unreachable)"
    df = pd.read_csv(io.StringIO(text))
    df.columns = ["date", "rate"]
    df["date"] = pd.to_datetime(df["date"])
    df["rate"] = pd.to_numeric(df["rate"], errors="coerce")
    return df.dropna().reset_index(drop=True), "FRED DTB3"


def sanity(df: pd.DataFrame) -> dict:
    gaps = df["date"].diff().dt.days.fillna(0)
    return {
        "first": str(df["date"].iloc[0].date()),
        "last": str(df["date"].iloc[-1].date()),
        "rows": int(len(df)),
        "max_gap_days": int(gaps.max()),
        "dates_sorted": bool(df["date"].is_monotonic_increasing),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="overwrite existing files")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "files": {}}

    for ticker, label in TICKERS.items():
        path = RAW / f"{ticker}.csv"
        if path.exists() and not args.refresh:
            df = pd.read_csv(path, parse_dates=["date"])
            print(f"{ticker}: kept existing file")
        else:
            df = fetch_ticker(ticker)
            if df is None:
                print(f"{ticker}: NO DATA (recorded in manifest)")
                manifest["files"][ticker] = {"label": label, "status": "no data"}
                continue
            df.to_csv(path, index=False, date_format="%Y-%m-%d")
            print(f"{ticker}: {len(df)} rows")
            time.sleep(2)
        info = sanity(df)
        info.update(
            label=label,
            status="ok",
            last_close=round(float(df["close"].iloc[-1]), 2),
            dividend_rows=int((df["dividend"] > 0).sum()),
            capgain_rows=int((df["capgain"] > 0).sum()),
            sha256=_sha256(path),
        )
        manifest["files"][ticker] = info

    path = RAW / "DTB3.csv"
    source = "existing file"
    if path.exists() and not args.refresh:
        df = pd.read_csv(path, parse_dates=["date"])
    else:
        df, source = fetch_fred()
        df.to_csv(path, index=False, date_format="%Y-%m-%d")
    info = sanity(df)
    info.update(label=f"3-month Treasury bill rate, percent; source: {source}", status="ok", sha256=_sha256(path))
    manifest["files"]["DTB3"] = info

    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
