import json
from datetime import date

import pandas as pd
import pytest

from stocks.live import config as cfgmod
from stocks.live.broker import PaperBroker, commission
from stocks.live.config import Config
from stocks.live.marketdata import RAW
from stocks.live.runner import Bot
from stocks.live.strategy import decide, total_return_level

# Price files the replay test reads; they are not part of the repository.
REPLAY_FILES = ("SPY", "SPYM", "VFINX", "VGTSX", "VBMFX", "QQQ", "EFA", "DTB3")


class FakeSource:
    def __init__(self, sig: pd.DataFrame, trd: pd.DataFrame):
        self.data = {"SPY": sig, "SPYM": trd}
        self.until = None

    def bars(self, t):
        df = self.data[t]
        return df if self.until is None else df[df.index <= self.until]


def rising_then_falling(n_up=280, n_down=60):
    days = pd.bdate_range("2020-01-01", periods=n_up + n_down)
    up = [100 * (1.002**i) for i in range(n_up)]
    down = [up[-1] * (0.985 ** (i + 1)) for i in range(n_down)]
    closes = up + down
    df = pd.DataFrame({"close": closes, "dividend": 0.0}, index=days)
    trd = df.copy()
    trd["close"] = trd["close"] * 0.5  # ~50-80 USD share
    return df, trd


def run_days(bot, src, days):
    for d in days:
        src.until = d
        bot.run(today=d.date())


@pytest.fixture
def setup(tmp_path):
    sig, trd = rising_then_falling()
    src = FakeSource(sig, trd)
    bot = Bot(Config(state_dir=tmp_path), src)
    return bot, src, sig


def events(tmp_path, name):
    p = tmp_path / "log.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in open(p, encoding="utf-8") if f'"event": "{name}"' in l]


def test_unfinished_bar_is_dropped_during_session():
    from stocks.live.marketdata import drop_unfinished

    days = pd.bdate_range("2026-11-19", "2026-11-23")
    df = pd.DataFrame({"close": 1.0, "dividend": 0.0}, index=days)
    during = pd.Timestamp("2026-11-23 14:59", tz="UTC")  # 09:59 New York
    after = pd.Timestamp("2026-11-23 21:30", tz="UTC")  # 16:30 New York
    assert drop_unfinished(df, during).index[-1] == pd.Timestamp("2026-11-20")
    assert drop_unfinished(df, after).index[-1] == pd.Timestamp("2026-11-23")


def test_live_mode_is_blocked():
    with pytest.raises(cfgmod.LiveTradingBlocked):
        cfgmod.load("live")


def test_commission_rules():
    c = Config()
    assert commission(c, 1, 81.27) == pytest.approx(0.35)
    assert commission(c, 1, 20.0) == pytest.approx(0.20)  # 1% cap
    assert commission(c, 200, 50.0) == pytest.approx(0.70)  # per-share above minimum


def test_paper_buy_whole_shares_and_sell():
    c = Config()
    st = {"cash": 100.0, "shares": 0}
    b = PaperBroker(c, st)
    f = b.buy_all(81.27)
    assert f.shares == 1 and st["shares"] == 1
    assert st["cash"] == pytest.approx(100 - 81.27 * 1.0005 - 0.35)
    s = b.sell_all(90.0)
    assert s.shares == 1 and st["shares"] == 0
    assert b.buy_all(500.0) is None  # cannot afford one share


def test_buys_in_uptrend_and_sells_in_downtrend(setup, tmp_path):
    bot, src, sig = setup
    run_days(bot, src, sig.index)
    trades = events(tmp_path, "trade")
    assert [t["side"] for t in trades][:2] == ["BUY", "SELL"]
    for t in trades:  # trades only on the first trading day of a month
        d = pd.Timestamp(t["day"])
        prev = sig.index[sig.index.get_loc(d) - 1]
        assert prev.month != d.month


def test_idempotent_rerun_same_day(setup, tmp_path):
    bot, src, sig = setup
    run_days(bot, src, sig.index[:260])
    before = json.dumps(bot.state, sort_keys=True)
    n = sum(1 for _ in open(tmp_path / "log.jsonl"))
    bot.run(today=sig.index[259].date())  # same day again
    assert json.dumps(bot.state, sort_keys=True) == before
    assert len(events(tmp_path, "trade")) == len([l for l in open(tmp_path / "log.jsonl") if '"event": "trade"' in l])
    assert sum(1 for _ in open(tmp_path / "log.jsonl")) == n + 1  # only a no_new_bar line


def test_state_survives_restart(setup, tmp_path):
    bot, src, sig = setup
    run_days(bot, src, sig.index[:260])
    bot2 = Bot(Config(state_dir=tmp_path), src)
    assert bot2.state == bot.state


def test_kill_switch_blocks_orders(setup, tmp_path):
    bot, src, sig = setup
    (tmp_path / "KILL").write_text("")
    run_days(bot, src, sig.index)
    assert events(tmp_path, "trade") == []
    assert events(tmp_path, "kill_switch_blocked")
    assert bot.state["shares"] == 0 and bot.state["cash"] == 100.0


def test_stale_data_blocks_trading(setup, tmp_path):
    bot, src, sig = setup
    src.until = sig.index[260]
    out = bot.run(today=(sig.index[260] + pd.Timedelta(days=10)).date())
    assert out == [] and events(tmp_path, "stale_data")
    assert bot.state["last_bar"] is None


def test_first_run_does_not_backfill(setup, tmp_path):
    bot, src, sig = setup
    src.until = sig.index[300]
    bot.run(today=sig.index[300].date())
    assert bot.state["last_bar"] == str(sig.index[300].date())
    assert events(tmp_path, "trade") == []


def test_catch_up_after_downtime_is_marked_late(setup, tmp_path):
    bot, src, sig = setup
    run_days(bot, src, sig.index[:200])
    src.until = sig.index[-1]
    bot.run(today=sig.index[-1].date())  # bot was down for ~140 days
    late = [t for t in events(tmp_path, "trade") if t["late"]]
    assert late, "trades during catch-up must be flagged late"


def test_dividend_credited_net_of_withholding(tmp_path):
    sig, trd = rising_then_falling()
    src = FakeSource(sig, trd)
    bot = Bot(Config(state_dir=tmp_path), src)
    run_days(bot, src, sig.index[:270])
    shares = bot.state["shares"]
    assert shares > 0, "the uptrend should be held by day 270"
    cash = bot.state["cash"]
    trd.loc[trd.index[270], "dividend"] = 1.0
    run_days(bot, src, sig.index[270:271])
    divs = events(tmp_path, "dividend")
    assert len(divs) == 1 and divs[0]["credited"] == pytest.approx(0.75 * shares)
    assert bot.state["cash"] == pytest.approx(cash + 0.75 * shares)


def test_decide_matches_definition():
    days = pd.bdate_range("2020-01-01", periods=300)
    df = pd.DataFrame({"close": [100 + i for i in range(300)], "dividend": 0.0}, index=days)
    lv = total_return_level(df)
    me = lv.groupby([lv.index.year, lv.index.month]).tail(1)
    assert decide(lv, me.index[-2], 10) is True
    assert decide(lv, me.index[3], 10) is None  # not enough months


@pytest.mark.skipif(
    not all((RAW / f"{t}.csv").exists() for t in REPLAY_FILES),
    reason="needs price data in data/raw (python -m stocks.fetch)",
)
def test_replay_matches_backtest_short_window():
    from stocks.live.replay import replay

    res = replay("2019-06-01", "2021-06-30")
    assert res["compared_from"] is not None
    assert res["mismatches"] == []
