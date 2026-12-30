import math

import pandas as pd
import pytest

from stocks import checks
from stocks.candidates import _expand, daily_trend, monthly_vol_ok, trend_filter, trend_vol, turn_of_month
from stocks.costs import ALPACA, IBKR
from stocks.engine import CASH, Result, simulate


def cal(n=60, start="2020-01-01"):
    return pd.bdate_range(start, periods=n)


def flat_rets(c, daily=0.0, name="SP500"):
    df = pd.DataFrame({"price": daily, "gross": daily, "net": daily}, index=c)
    return {name: df}


# --- costs -----------------------------------------------------------------
def test_ibkr_whole_share_fraction_spym():
    assert IBKR.invested_fraction("SP500") == pytest.approx(0.8127)


def test_ibkr_cannot_buy_qqqm():
    assert IBKR.invested_fraction("NDX") is None


def test_alpaca_fully_invested():
    assert ALPACA.invested_fraction("NDX") == 1.0


def test_ibkr_order_cost_min_commission_and_cap():
    # 81.27 USD order: min 0.35 USD (< 1% cap of 0.81) + 0.05% slippage
    assert IBKR.order_cost(0.8127) == pytest.approx(0.0035 + 0.0005 * 0.8127)
    # tiny order: 1% cap applies
    assert IBKR.order_cost(0.10) == pytest.approx(0.001 + 0.0005 * 0.10)


def test_doubled_costs():
    assert IBKR.doubled().order_cost(0.8127) == pytest.approx(2 * IBKR.order_cost(0.8127))


# --- engine ----------------------------------------------------------------
def test_buy_cost_and_return_on_constant_growth():
    c = cal(3)
    rets = flat_rets(c, 0.01)
    pos = pd.Series(["SP500"] * 3, index=c, dtype=object)
    r = simulate(pos, rets, ALPACA)
    expected = (1 - 0.0005) * 1.01**3
    assert r.equity.iloc[-1] == pytest.approx(expected)
    assert r.orders == 1


def test_uninvested_remainder_earns_nothing():
    c = cal(1)
    rets = flat_rets(c, 0.10)
    pos = pd.Series(["SP500"], index=c, dtype=object)
    r = simulate(pos, rets, IBKR)
    cost = IBKR.order_cost(0.8127)
    assert r.equity.iloc[-1] == pytest.approx((1 - cost) * (1 + 0.8127 * 0.10))


def test_round_trip_counts_two_orders_and_one_trade():
    c = cal(4)
    rets = flat_rets(c, 0.0)
    pos = pd.Series(["SP500", "SP500", CASH, CASH], index=c, dtype=object)
    r = simulate(pos, rets, ALPACA)
    assert r.orders == 2
    assert len(r.trade_returns) == 1
    assert r.trade_returns[0] == pytest.approx((1 - 0.0005) ** 2 - 1)


def test_missing_return_raises():
    c = cal(3)
    rets = flat_rets(c[:2], 0.0)
    pos = pd.Series(["SP500"] * 3, index=c, dtype=object)
    with pytest.raises(ValueError):
        simulate(pos, rets, ALPACA)


# --- no look-ahead ---------------------------------------------------------
def test_monthly_decision_takes_effect_two_days_later():
    c = cal(10)
    pos = _expand({c[3]: "SP500"}, c)
    assert pos.iloc[4] is None  # trade day: return still not held
    assert pos.iloc[5] == "SP500"


def test_trend_filter_ignores_future_prices():
    c = pd.bdate_range("2019-01-01", "2021-12-31")
    base = pd.Series(0.001, index=c)
    a = flat_rets(c)
    a["SP500"]["gross"] = base
    b = flat_rets(c)
    b["SP500"]["gross"] = base.copy()
    b["SP500"].loc[b["SP500"].index > "2021-06-30", "gross"] = -0.05  # crash later
    pa, pb = trend_filter(c, a, 10), trend_filter(c, b, 10)
    cut = pd.Timestamp("2021-07-01")
    assert pa[pa.index < cut].equals(pb[pb.index < cut])


def test_turn_of_month_holds_last_day_plus_n():
    c = pd.bdate_range("2021-01-01", "2021-03-31")
    rets = flat_rets(c)
    pos = turn_of_month(c, rets, 3)
    feb_last = c[c.month == 2][-1]  # January is the window's first month
    i = list(c).index(feb_last)
    assert all(pos.iloc[i + k] == "SP500" for k in range(4))
    assert pos.iloc[i + 4] == CASH
    assert pos.iloc[i - 1] == CASH


# --- round 2: volatility exit ---------------------------------------------
def noisy_rets(c, seed=1, scale=0.01):
    import numpy as np

    rng = np.random.default_rng(seed)
    g = pd.Series(0.0005 + scale * rng.standard_normal(len(c)), index=c)
    df = pd.DataFrame({"price": g, "gross": g, "net": g}, index=c)
    return {"SP500": df}


def test_vol_needs_warmup_and_skips_first_month():
    c = pd.bdate_range("2000-01-15", "2007-12-31")  # partial first month
    rets = noisy_rets(c)
    vol = monthly_vol_ok(rets["SP500"], 0.5)
    first = min(vol)
    # Jan 2000 is partial and skipped; 60 valid months run Feb 2000 - Jan 2005
    assert first.year == 2005 and first.month == 1


def test_vol_uses_only_past_data():
    c = pd.bdate_range("2000-01-01", "2009-12-31")
    a = noisy_rets(c, seed=2)
    b = noisy_rets(c, seed=2)
    later = b["SP500"].index > "2008-01-01"
    b["SP500"].loc[later, "gross"] *= 5  # violent future
    va, vb = monthly_vol_ok(a["SP500"], 0.5), monthly_vol_ok(b["SP500"], 0.5)
    early = [d for d in va if d < pd.Timestamp("2008-01-01")]
    assert early and all(va[d] == vb[d] for d in early)


def test_vol_exit_triggers_on_turbulent_month():
    c = pd.bdate_range("2000-01-01", "2006-06-30")
    rets = noisy_rets(c, seed=3, scale=0.005)
    may = (rets["SP500"].index >= "2006-05-01") & (rets["SP500"].index <= "2006-05-31")
    rets["SP500"].loc[may, "gross"] *= 6  # 36x the variance
    vol = monthly_vol_ok(rets["SP500"], 0.5)
    may_end = max(d for d in vol if d.month == 5 and d.year == 2006)
    apr_end = max(d for d in vol if d.month == 4 and d.year == 2006)
    assert vol[apr_end] is True and vol[may_end] is False


def test_av_never_in_when_a_is_out():
    c = pd.bdate_range("1995-01-01", "2010-12-31")
    rets = noisy_rets(c, seed=4)
    pa, pv = trend_filter(c, rets, 10), trend_vol(c, rets, 0.5)
    both = pa.notna() & pv.notna()
    assert both.any()
    assert not ((pv == "SP500") & (pa == CASH) & both).any()


# --- round 3: daily trend --------------------------------------------------
def path_rets(c, levels):
    lv = pd.Series(levels, index=c, dtype=float)
    r = lv / lv.shift(1) - 1
    r.iloc[0] = 0.001  # first-day change (not used by a 3-day average test)
    df = pd.DataFrame({"price": r, "gross": r, "net": r}, index=c)
    return {"SP500": df}


def test_daily_trend_band_and_timing():
    c = cal(12)
    # flat at 100, then a 0.5% rise (inside band), then a 5% rise (buy signal)
    lv = [100, 100, 100, 100, 100.5, 100.5, 105, 105, 105, 105, 105, 105]
    rets = path_rets(c, lv)
    pos = daily_trend(c, rets, 3)
    assert pos.iloc[2] == CASH  # starts in cash once the 3-day average exists
    assert all(pos.iloc[k] == CASH for k in range(2, 8))  # signal on day 6 -> held from day 8
    assert pos.iloc[8] == "SP500"


def test_daily_trend_sell_signal():
    c = cal(14)
    lv = [100, 100, 100, 106, 106, 106, 106, 106, 106, 90, 90, 90, 90, 90]
    pos = daily_trend(c, path_rets(c, lv), 3)
    assert pos.iloc[5] == "SP500"  # bought on signal day 3 -> held from day 5
    assert pos.iloc[10] == "SP500" and pos.iloc[11] == CASH  # sell signal day 9 -> out from day 11


def test_daily_trend_ignores_future():
    c = pd.bdate_range("2010-01-01", periods=600)
    a = noisy_rets(c, seed=5)
    b = noisy_rets(c, seed=5)
    b["SP500"].loc[c[400:], "price"] = -0.03
    pa, pb = daily_trend(c, a, 200), daily_trend(c, b, 200)
    # positions up to day 401 depend only on signals up to day 399
    assert pa.iloc[:402].equals(pb.iloc[:402])


# --- checks ----------------------------------------------------------------
def res(values, start="2000-01-03", trades=None):
    idx = pd.bdate_range(start, periods=len(values), freq="365D")
    return Result(pd.Series(values, index=idx), trades or [])


def test_check1_needs_20_years_and_start_before_2000():
    assert checks.check1_long_enough(res([1.0] * 25, start="1999-12-01"))
    assert not checks.check1_long_enough(res([1.0] * 25, start="2001-01-01"))
    assert not checks.check1_long_enough(res([1.0] * 10, start="1999-01-01"))


def test_check6_drops_best_5pct():
    assert not checks.check6_not_lucky(res([1, 1], trades=[0.5] + [-0.01] * 19))
    assert checks.check6_not_lucky(res([1, 1], trades=[0.5] + [0.01] * 19))


def test_check8_limit():
    assert checks.check8_drawdown(res([1.0, 0.76, 1.0]))
    assert not checks.check8_drawdown(res([1.0, 0.74, 1.0]))


def test_check7_ratio():
    good = res([1.0, 0.9, 1.2])
    hold = res([1.0, 0.5, 1.3])
    assert checks.check7_other_market(good, hold)
    assert math.isfinite(good.mar)
