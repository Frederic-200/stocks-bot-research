"""Brokers the bot can use. Only paper brokers exist; there is no live broker.

- PaperBroker: local simulation of a whole-share IBKR-style account
  (0.35 USD minimum commission, 0.0035 USD/share, capped at 1% of the
  order; 0.05% slippage). No account or network needed.
- AlpacaPaperBroker: Alpaca's paper API (simulated money). The base URL is
  fixed to the paper endpoint. Keys come from environment variables
  APCA_API_KEY_ID / APCA_API_SECRET_KEY. NOT tested against Alpaca yet:
  it needs an Alpaca paper account.
"""
from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import Config

ALPACA_PAPER_URL = "https://paper-api.alpaca.markets"


@dataclass
class Fill:
    side: str
    shares: int
    price: float
    commission: float

    def as_dict(self) -> dict:
        return {"side": self.side, "shares": self.shares, "price": round(self.price, 4), "commission": round(self.commission, 4)}


def commission(cfg: Config, shares: int, price: float) -> float:
    if shares <= 0:
        return 0.0
    c = max(cfg.min_commission, cfg.per_share * shares)
    return min(c, cfg.commission_cap * shares * price)


class PaperBroker:
    def __init__(self, cfg: Config, state: dict):
        self.cfg = cfg
        self.state = state  # keys: cash, shares

    def position(self) -> int:
        return int(self.state["shares"])

    def cash(self) -> float:
        return float(self.state["cash"])

    def buy_all(self, price: float) -> Fill | None:
        p = price * (1 + self.cfg.slippage)
        cash = self.cash()
        shares = int(math.floor(cash / p))
        while shares > 0 and shares * p + commission(self.cfg, shares, p) > cash:
            shares -= 1
        if shares == 0:
            return None
        c = commission(self.cfg, shares, p)
        self.state["cash"] = cash - shares * p - c
        self.state["shares"] = self.position() + shares
        return Fill("BUY", shares, p, c)

    def sell_all(self, price: float) -> Fill | None:
        shares = self.position()
        if shares == 0:
            return None
        p = price * (1 - self.cfg.slippage)
        c = commission(self.cfg, shares, p)
        self.state["cash"] = self.cash() + shares * p - c
        self.state["shares"] = 0
        return Fill("SELL", shares, p, c)

    def credit_dividend(self, per_share: float) -> float:
        amount = per_share * self.position() * (1 - self.cfg.withholding)
        self.state["cash"] = self.cash() + amount
        return amount


class AlpacaPaperBroker:
    """Market-on-close orders on Alpaca's PAPER API. Untested (no account yet)."""

    def __init__(self, cfg: Config, symbol: str):
        self.cfg = cfg
        self.symbol = symbol
        self.key = os.environ.get("APCA_API_KEY_ID")
        self.secret = os.environ.get("APCA_API_SECRET_KEY")
        if not self.key or not self.secret:
            raise SystemExit("alpaca-paper mode needs APCA_API_KEY_ID and APCA_API_SECRET_KEY in the environment")

    def _call(self, method: str, path: str, body: dict | None = None) -> dict | list:
        req = urllib.request.Request(
            ALPACA_PAPER_URL + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode() or "{}")

    def position(self) -> int:
        try:
            pos = self._call("GET", f"/v2/positions/{self.symbol}")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return 0
            raise
        return int(float(pos.get("qty", 0)))

    def cash(self) -> float:
        return float(self._call("GET", "/v2/account")["cash"])

    def submit(self, side: str, shares: int) -> dict:
        """Whole-share market-on-close order (time_in_force 'cls')."""
        if shares <= 0:
            return {}
        return self._call("POST", "/v2/orders", {"symbol": self.symbol, "qty": str(shares), "side": side.lower(), "type": "market", "time_in_force": "cls"})
