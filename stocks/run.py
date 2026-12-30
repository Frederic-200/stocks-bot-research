"""Run candidates A, B, C against the eight locked checks.

Usage: python -m stocks.run            (writes research/log.csv, prints a summary)
       python -m stocks.run --sanity   (known-fact checks on the data and engine only)
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import pandas as pd

from . import checks
from .candidates import MAIN_SETTING, PUBLISHED, ROUNDS, SETTINGS, build, buy_and_hold
from .costs import ALPACA, IBKR, CostCase
from .data import load_all, market_returns
from .engine import Result, simulate

OUT = Path(__file__).resolve().parent.parent / "research"

# Check 7 variants: (label, build kwargs, yardstick market, cost case, note)
OTHER_MARKETS = {
    "A": [
        ("Nasdaq-100", {"market": "NDX"}, "NDX", ALPACA, "QQQM costs 251 USD: cannot buy whole at 100 USD, judged fractional"),
        ("Non-US stocks", {"market": "NONUS"}, "NONUS", IBKR, ""),
    ],
    "C": [
        ("Nasdaq-100", {"market": "NDX"}, "NDX", ALPACA, "QQQM costs 251 USD: cannot buy whole at 100 USD, judged fractional"),
        ("Non-US stocks", {"market": "NONUS"}, "NONUS", IBKR, ""),
    ],
    "D": [
        ("Nasdaq-100", {"market": "NDX"}, "NDX", ALPACA, "QQQM costs 251 USD: cannot buy whole at 100 USD, judged fractional"),
        ("Non-US stocks", {"market": "NONUS"}, "NONUS", IBKR, ""),
    ],
    "AV": [
        ("Nasdaq-100", {"market": "NDX"}, "NDX", ALPACA, "QQQM costs 251 USD: cannot buy whole at 100 USD, judged fractional"),
        ("Non-US stocks", {"market": "NONUS"}, "NONUS", IBKR, ""),
    ],
    "B": [
        ("US leg = Nasdaq-100", {"us": "NDX"}, "NDX", ALPACA, "QQQM costs 251 USD: cannot buy whole at 100 USD, judged fractional"),
        ("Non-US leg = EFA", {"nonus": "EFA"}, "SP500", IBKR, ""),
    ],
}


def window_start(pos: pd.Series) -> pd.Timestamp:
    return pos.dropna().index[0]


def pair(pos, hold_market, rets, cal, case: CostCase, start=None) -> tuple[Result, Result]:
    s = start if start is not None else window_start(pos)
    r = simulate(pos, rets, case, start=s)
    h = simulate(buy_and_hold(hold_market, cal, r.equity.index[0]), rets, case, start=r.equity.index[0])
    return r, h


def row(cand, setting, test, case, r: Result, h: Result | None, passed=None, note=""):
    return {
        "candidate": cand,
        "setting": setting,
        "test": test,
        "cost_case": case.name,
        "start": str(r.equity.index[0].date()),
        "end": str(r.equity.index[-1].date()),
        "years": round(r.years, 1),
        "cagr_pct": round(100 * r.cagr, 2),
        "max_dd_pct": round(100 * r.max_drawdown, 1),
        "mar": round(r.mar, 3),
        "orders": r.orders,
        "trades": len(r.trade_returns),
        "hold_cagr_pct": round(100 * h.cagr, 2) if h else "",
        "hold_max_dd_pct": round(100 * h.max_drawdown, 1) if h else "",
        "hold_mar": round(h.mar, 3) if h else "",
        "pass": "" if passed is None else ("PASS" if passed else "FAIL"),
        "note": note,
    }


def run_candidate(cand, cal, rets, tb):
    rows, verdict = [], {}
    main = MAIN_SETTING[cand]
    pos = build(cand, main, cal, rets, tb)

    r, h = pair(pos, "SP500", rets, cal, IBKR)
    verdict[1] = checks.check1_long_enough(r)
    rows.append(row(cand, main, "check1 long enough", IBKR, r, h, verdict[1]))
    verdict[2] = checks.beats_hold(r, h)
    rows.append(row(cand, main, "check2 beats buy-and-hold", IBKR, r, h, verdict[2]))
    verdict[6] = checks.check6_not_lucky(r)
    rows.append(row(cand, main, "check6 without best 5% trades", IBKR, r, h, verdict[6]))
    verdict[8] = checks.check8_drawdown(r)
    rows.append(row(cand, main, "check8 worst drop <= 25%", IBKR, r, h, verdict[8]))

    r3, h3 = pair(pos, "SP500", rets, cal, IBKR.doubled())
    verdict[3] = checks.beats_hold(r3, h3)
    rows.append(row(cand, main, "check3 double costs", IBKR.doubled(), r3, h3, verdict[3]))

    after = pd.Timestamp(f"{int(PUBLISHED[cand]) + 1}-01-01")
    r4, h4 = pair(pos, "SP500", rets, cal, IBKR, start=max(after, window_start(pos)))
    verdict[4] = checks.beats_hold(r4, h4)
    rows.append(row(cand, main, f"check4 after publication ({after.year}-)", IBKR, r4, h4, verdict[4]))

    ok5 = True
    for s in SETTINGS[cand]:
        p = build(cand, s, cal, rets, tb)
        r5, h5 = pair(p, "SP500", rets, cal, IBKR)
        good = checks.beats_hold(r5, h5)
        ok5 &= good
        rows.append(row(cand, s, "check5 setting", IBKR, r5, h5, good))
    verdict[5] = ok5

    ok7 = True
    for label, kw, hold_m, case, note in OTHER_MARKETS[cand]:
        p = build(cand, main, cal, rets, tb, **kw)
        r7, h7 = pair(p, hold_m, rets, cal, case)
        good = checks.check7_other_market(r7, h7)
        ok7 &= good
        rows.append(row(cand, main, f"check7 {label}", case, r7, h7, good, note))
    verdict[7] = ok7

    # Information only (not judged): fractional broker, and cash earning T-bills.
    ra, ha = pair(pos, "SP500", rets, cal, ALPACA)
    rows.append(row(cand, main, "info: Alpaca-like costs", ALPACA, ra, ha, None, "not judged"))
    s0 = window_start(pos)
    rt = simulate(pos, rets, ALPACA, cash_rate=tb, start=s0)
    rows.append(row(cand, main, "info: Alpaca-like, cash earns T-bills", ALPACA, rt, ha, None, "not judged"))
    return rows, verdict


def sanity() -> None:
    cal, rets, tb = load_all()
    sp = rets["SP500"]
    idx = (1 + sp["gross"]).cumprod()
    w = idx["2007-01-01":"2009-12-31"]
    dd = (w / w.cummax() - 1).min()
    print(f"S&P 500 total-return worst fall 2007-09: {100 * dd:.1f}%  (published: about -55%)")
    a = idx["1993-02-01":]
    yrs = (a.index[-1] - a.index[0]).days / 365.25
    print(f"S&P 500 total return per year {a.index[0].date()} to {a.index[-1].date()}: {100 * ((a.iloc[-1] / a.iloc[0]) ** (1 / yrs) - 1):.2f}%  (published: about 10%)")
    vf = market_returns("SP500")  # spliced; compare raw VFINX and SPY on the overlap
    from .data import _load, _returns

    v = (1 + _returns(_load("VFINX"))["gross"]["1993-02-01":]).prod()
    s = (1 + _returns(_load("SPY"))["gross"]["1993-02-01":]).prod()
    print(f"VFINX vs SPY growth since 1993-02 (should be close): {v:.2f}x vs {s:.2f}x")
    for m, r in rets.items():
        print(f"{m}: {r.index[0].date()} to {r.index[-1].date()}, {len(r)} days, worst day {100 * r['gross'].min():.1f}%, best day {100 * r['gross'].max():.1f}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sanity", action="store_true")
    ap.add_argument("--round", type=int, default=1, choices=sorted(ROUNDS))
    args = ap.parse_args()
    if args.sanity:
        sanity()
        return
    cal, rets, tb = load_all()
    OUT.mkdir(exist_ok=True)
    all_rows, summary = [], {}
    for cand in ROUNDS[args.round]:
        rows, verdict = run_candidate(cand, cal, rets, tb)
        all_rows += rows
        summary[cand] = verdict
    log_name = "log.csv" if args.round == 1 else f"log-round{args.round}.csv"
    with open(OUT / log_name, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        wr.writeheader()
        wr.writerows(all_rows)
    for r in all_rows:
        print(
            f"{r['candidate']:<2} {r['setting']:>3} {r['test']:<42} {r['cost_case']:<7} {r['start']}..{r['end']} "
            f"CAGR {r['cagr_pct']:>6} DD {r['max_dd_pct']:>6} MAR {r['mar']:>6} | hold CAGR {r['hold_cagr_pct']:>6} "
            f"DD {r['hold_max_dd_pct']:>6} MAR {r['hold_mar']:>6} | orders {r['orders']:>4} {r['pass']} {r['note']}"
        )
    print()
    for cand, v in summary.items():
        failed = [k for k in sorted(v) if not v[k]]
        print(f"{cand}: {'PASSES ALL 8' if not failed else 'FAILS checks ' + ', '.join(map(str, failed))}")


if __name__ == "__main__":
    main()
