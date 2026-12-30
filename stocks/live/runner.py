"""Daily paper-trading run for strategy A.

Run once a day after the US close (any time after 16:15 New York):
    python -m stocks.live.runner            # paper (local simulation)
    python -m stocks.live.runner --status   # print state, change nothing

Each new bar is processed once, in date order (catch-up after downtime is
logged as late). On the first trading day of a month, the decision from the
previous month-end close is executed at that day's close: the same timing as
the back-test (decide at month-end close, trade at the next day's close).
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from . import strategy
from .broker import PaperBroker
from .config import Config, load
from .marketdata import CsvSource, YahooSource


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Bot:
    def __init__(self, cfg: Config, source, alert=None):
        self.cfg = cfg
        self.source = source
        self.alert = alert or (lambda msg: None)
        cfg.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = cfg.state_dir / "state.json"
        self.log_path = cfg.state_dir / "log.jsonl"
        self.state = self._load_state()

    # --- persistence ---------------------------------------------------
    def _load_state(self) -> dict:
        if self.state_path.exists():
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        return {"cash": self.cfg.start_cash, "shares": 0, "last_bar": None, "holding": False, "created": _now()}

    def _save_state(self) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_path)  # atomic on the same disk

    def log(self, event: str, **fields) -> None:
        rec = {"at": _now(), "event": event, **fields}
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    # --- one run -------------------------------------------------------
    def run(self, today: date | None = None) -> list[dict]:
        """Process all bars not yet seen. Returns the log records written for trades."""
        sig = self.source.bars(self.cfg.signal_ticker)
        trd = self.source.bars(self.cfg.trade_ticker)
        newest = min(sig.index[-1], trd.index[-1])
        today = today or datetime.now(timezone.utc).date()
        if (pd.Timestamp(today) - newest).days > self.cfg.stale_days:
            msg = f"stale data: newest bar {newest.date()} is more than {self.cfg.stale_days} days old; no trading"
            self.log("stale_data", newest=str(newest.date()))
            self.alert(msg)
            return []

        level = strategy.total_return_level(sig)
        last = pd.Timestamp(self.state["last_bar"]) if self.state["last_bar"] else None
        days = sig.index[(sig.index <= newest) & ((sig.index > last) if last is not None else True)]
        if len(days) == 0:
            self.log("no_new_bar", newest=str(newest.date()))
            return []
        if last is None:  # first run: start from the newest bar, no back-filling
            days = days[-1:]
        trades = []
        for d in days:
            trades += self._process_bar(d, sig, trd, level, late=(d != days[-1]))
        return trades

    def _process_bar(self, d, sig, trd, level, late: bool) -> list[dict]:
        out = []
        broker = PaperBroker(self.cfg, self.state)
        prev_idx = sig.index.get_loc(d) - 1
        if d not in trd.index:
            self.log("missing_trade_bar", day=str(d.date()))
            self.state["last_bar"] = str(d.date())
            self._save_state()
            return out
        price = float(trd.loc[d, "close"])

        div = float(trd.loc[d, "dividend"])
        if div > 0 and broker.position() > 0:
            amt = broker.credit_dividend(div)
            self.log("dividend", day=str(d.date()), per_share=div, credited=round(amt, 4))

        if prev_idx >= 0:
            prev = sig.index[prev_idx]
            if prev.month != d.month:  # d is the first trading day of a new month
                want = strategy.decide(level, prev, self.cfg.months)
                if want is not None:
                    self.log("decision", month_end=str(prev.date()), hold=want, late=late)
                    if want != self.state["holding"]:
                        if self.cfg.kill_file.exists():
                            self.log("kill_switch_blocked", day=str(d.date()), wanted_hold=want)
                            self.alert(f"KILL file present: did not {'buy' if want else 'sell'} on {d.date()}")
                        else:
                            fill = broker.buy_all(price) if want else broker.sell_all(price)
                            self.state["holding"] = want
                            rec = {"day": str(d.date()), "late": late, **(fill.as_dict() if fill else {"side": "BUY" if want else "SELL", "shares": 0})}
                            if want and fill is None:
                                rec["note"] = "cash too small for one share"
                            self.log("trade", **rec)
                            out.append(rec)
                            self.alert(f"[PAPER] {rec['side']} {rec['shares']} {self.cfg.trade_ticker} at {price:.2f} on {d.date()}")

        equity = broker.cash() + broker.position() * price
        self.state["last_bar"] = str(d.date())
        self.state["equity"] = round(equity, 4)
        self._save_state()
        return out


def telegram_alert(msg: str) -> None:
    """Sends only if PSTOCKS_TELEGRAM_TOKEN and PSTOCKS_TELEGRAM_CHAT are set; otherwise prints."""
    print(msg)
    token, chat = os.environ.get("PSTOCKS_TELEGRAM_TOKEN"), os.environ.get("PSTOCKS_TELEGRAM_CHAT")
    if not token or not chat:
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": "[p-stocks] " + msg}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20)
    except Exception as exc:  # an alert failure must not stop the bot
        print(f"telegram alert failed: {type(exc).__name__}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true", help="print state and exit")
    ap.add_argument("--offline", action="store_true", help="use data/raw CSVs instead of Yahoo")
    ap.add_argument("--state-dir", type=Path, default=None)
    args = ap.parse_args()
    cfg = load(state_dir=args.state_dir)
    if cfg.mode == "alpaca-paper":
        raise SystemExit("alpaca-paper mode is written (stocks/live/broker.py) but not wired in yet; see docs/DEPLOY.md")
    source = CsvSource() if args.offline else YahooSource()
    bot = Bot(cfg, source, alert=telegram_alert)
    if args.status:
        print(json.dumps(bot.state, indent=2))
        return
    trades = bot.run()
    print(json.dumps({"state": bot.state, "trades": trades}, indent=2))


if __name__ == "__main__":
    main()
