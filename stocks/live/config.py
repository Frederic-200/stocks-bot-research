"""Bot settings. Secrets never live here: optional keys come from environment
variables (see docs/DEPLOY.md)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LIVE_DIR = ROOT / "data" / "live"

MODES = ("paper", "alpaca-paper", "live")


class LiveTradingBlocked(SystemExit):
    pass


@dataclass(frozen=True)
class Config:
    mode: str = "paper"
    signal_ticker: str = "SPY"  # long, liquid history for the signal
    trade_ticker: str = "SPYM"  # cheap S&P 500 ETF a 100 USD account can buy whole
    months: int = 10  # strategy A main setting (locked 2026-11-23)
    start_cash: float = 100.0
    min_commission: float = 0.35
    per_share: float = 0.0035
    commission_cap: float = 0.01  # of order value
    slippage: float = 0.0005
    withholding: float = 0.25
    stale_days: int = 4  # newest bar older than this (calendar days) -> no trading
    state_dir: Path = LIVE_DIR

    @property
    def kill_file(self) -> Path:
        return self.state_dir / "KILL"


def load(mode: str | None = None, state_dir: Path | None = None) -> Config:
    m = mode or os.environ.get("PSTOCKS_MODE", "paper")
    if m not in MODES:
        raise SystemExit(f"unknown mode {m!r}; choose one of {MODES}")
    if m == "live":
        raise LiveTradingBlocked(
            "Live trading is blocked: no strategy has passed the eight checks "
            "(docs/RESULTS.md) and docs/PRE-LIVE.md is not complete."
        )
    return Config(mode=m, state_dir=state_dir or LIVE_DIR)
