# Back-test results

Round limit: rounds 2, 3 and 4 at most after round 1 (decided 2026-11-23); the checks are never loosened.

## Round 3 (run 2026-11-23): D, daily 200-day average with 1% band

**Verdict: fails checks 2, 3, 5 and 8.** Per the terms agreed before the run, the research now **pauses**; round 4 stays unused. Plan: `ROUND3-PLAN.md`. Full numbers: `research/log-round3.csv`. Reproduce: `python -m stocks.run --round 3`.

| D setting 200 days, 1980-2026, judged case | Yearly return | Worst drop | Return / worst drop | Orders |
| :--- | ---: | ---: | ---: | ---: |
| D | 5.4% | -30.7% | 0.175 | 121 |
| Buy-and-hold, same window | 8.4% | -47.4% | 0.177 | 1 |
| A monthly (round 1, best so far) | 5.9% | -27.6% | 0.215 | 67 |

- **Check 8:** the sell signal came at the close of Friday 16 October 1987; with next-day execution the exit was at the close of Monday 19 October, the crash day itself. Then it bought back and was whipsawed through 1988, so the worst fall (Aug 1987 to Aug 1988) is -30.7%, worse than A's. This was named as the expected weakness before the run.
- **Check 2:** return per unit of risk 0.175 against buy-and-hold's 0.177: a hair behind.
- **Check 3:** doubled costs push it further behind (0.137).
- **Check 5:** the 150-day version is clearly worse (0.110); only the 250-day passes.
- **Passes:** check 4 (after 1995 it did better: 0.265 vs 0.181), 6, and 7 on both other markets.
- About 2.6 switches a year; in March 2020 it switched in and out five times in nine days.

**Lesson:** checking daily did not make the exit faster where it mattered. The sell signal itself only came the day before the crash, and the extra switching (whipsaw) cost more than the earlier exits saved.

## Overall after three rounds
Nothing passed. The best candidate is still round 1's monthly trend filter A, which failed only the 25% worst-drop check because of October 1987. For a 100 USD account, simply holding one low-cost S&P 500 ETF share is hard to beat: every timing rule here reduced the worst fall but gave up 2.5-3.5% a year of return, and whole-share and per-order costs weigh heavily at this size.

---

## Round 2 (run 2026-11-23): AV, trend filter + volatility exit

**Verdict: fails checks 3, 4, 7 and 8. Worse than plain A (which failed only 8).** Plan: `ROUND2-PLAN.md`. Full numbers: `research/log-round2.csv`. Reproduce: `python -m stocks.run --round 2`.

| AV setting 0.5, 1985-2026, judged case | Yearly return | Worst drop | Return / worst drop | Orders |
| :--- | ---: | ---: | ---: | ---: |
| AV | 5.1% | -27.6% | 0.185 | 85 |
| Buy-and-hold, same window | 8.6% | -47.4% | 0.182 | 1 |
| A alone (round 1, 1980-2026) | 5.9% | -27.6% | 0.215 | 67 |

- **Check 8 (worst drop):** still -27.6% in October 1987, as predicted before the run. September 1987 was calm, so the rule stayed in; it stepped out only after October.
- **Check 3 (double costs):** the extra exits add orders (85 vs 67), and with doubled costs it falls just behind buy-and-hold (0.152 vs 0.182).
- **Check 4 (after 2017):** 4.8% a year against 10.3% for buy-and-hold. It stepped out after turbulent months (March-June 2020, most of 2022, March-April 2025) and so missed the quick rebounds.
- **Check 7:** worse than holding non-US stocks (0.065 vs 0.086); fine on the Nasdaq-100.
- Spot checks: it is never in the market when A is out (0 days); its 93 exit months out of 503 are the turbulent ones (1987, 1998, 2000-02, 2008-09, 2011, 2020, 2022).

**Lesson:** the volatility exit acts AFTER a turbulent month, which in practice means after most of the fall and just before the rebound. In this real-time, all-in-or-out form it lowered the return without lowering the worst fall. This fits the later criticism of the paper (Cederburg et al., 2020).

---

# Round 1 (run 2026-11-23)

**Verdict: no candidate passed all eight locked checks.** A came closest (fails only check 8), B fails 2 checks, C fails 7. By the rules agreed before testing, none goes to paper trading as it stands.

Data to 2026-11-20. Judged case: a 100 USD account at IBKR, whole shares (one SPYM share = 81% invested, 19% idle), 0.35 USD per order, 0.05% slippage, 25% US dividend withholding, idle cash earns 0%. Full numbers per test: `research/log.csv`. Reproduce: `python -m stocks.run`.

## Summary (main setting, judged case)

| Candidate | Yearly return | Worst drop | Return / worst drop | Buy-and-hold: yearly, worst drop, ratio | Orders | Checks failed |
| :--- | ---: | ---: | ---: | :--- | ---: | :--- |
| A trend filter (10 months), 1980-2026 | 5.9% | -27.6% | 0.215 | 8.4%, -47.4%, 0.178 | 67 | **8** only |
| B dual momentum (12 months), 1997-2026 | 7.4% | -28.2% | 0.263 | 7.4%, -47.4%, 0.156 | 79 | **4, 8** |
| C turn of the month (3 days), 1980-2026 | -5.4% | -93.1% | -0.058 | 8.6%, -47.4%, 0.182 | 1,124 | 2, 3, 4, 5, 6, 7, 8 |

## What each result means

**A. Trend filter: fails only the worst-drop check, because of one day.**
- It earns less than buy-and-hold (5.9% vs 8.4% a year) but its worst fall is much smaller (-27.6% vs -47.4%), so the return per unit of risk is better. It survives double costs, works after its 2007 publication, works with 8 and 12 months too, does not rely on a few lucky trades, and holds up on the Nasdaq-100 and non-US stocks.
- Its only fall beyond 25% is the October 1987 crash (peak 25 Aug, trough 19 Oct 1987), including a single -20.5% day. A month-end rule cannot step aside in time for a one-day crash. Since 1988 its worst fall stayed under 25%.
- The check stays as agreed: 27.6% is more than 25%, so A fails.

**B. Dual momentum: good overall, but weak since its publication.**
- Over 1997-2026 it matched buy-and-hold's return (7.4%) with a much smaller worst fall. But after 2012 it earned 5.1% a year against buy-and-hold's 10.9%, with the same worst fall (-28.2%, the March 2020 crash). That is the "effects weaken after publication" warning coming true.

**C. Turn of the month: costs destroy it, as expected.**
- About 24 orders a year at 0.35 USD each on a 100 USD account costs roughly 8-9% a year. Even with zero commission (Alpaca-like case, not judged) it earned 3.6% a year against 10.4% for buy-and-hold. This confirms that a 100 USD account cannot afford monthly trading at IBKR.

## Lessons for a 100 USD account
1. **Whole shares cost about 1.7% a year on their own.** Buy-and-hold made 8.4% a year with one whole SPYM share (19 USD idle) against 10.1% fully invested. Fractional shares (as at Alpaca) matter more than any commission.
2. **Slow rules can work after costs; fast ones cannot.** A and B trade about 1.5 to 3 times a year and still beat buy-and-hold on risk; C trades 24 times a year and loses money.
3. **The trend filter's value is crash protection, not extra return.** It reduced the worst fall from about 47% to about 28%, but it gave up about 2.5% a year of return.

## Not verified / limits
- Yahoo data is unofficial; it matched published figures (2007-09 fall -55.2%, 1993-2026 return 10.4% a year, VFINX and SPY within 0.2%).
- FRED was unreachable; T-bill rates came from Yahoo's ^IRX, used only for B's signal and an information row.
- The invested share is held at a constant fraction (small daily rebalance approximation); dividend reinvestment costs are ignored.
- Before 1993 the S&P 500 uses the VFINX index fund; non-US stocks and bonds use VGTSX and VBMFX throughout (the plan said ETFs from their start; funds were kept throughout to avoid joining two different indexes; EFA is still tested in check 7 for B).
- Deviation from the plan, decided before results: the plan said cash earns the T-bill rate; the judged case uses 0%, because a broker pays little or no interest on a 100 USD balance. This only makes passing harder; the T-bill version is shown as an information row in the log (it does not change any verdict for A or B, since their failures are checks 4 and 8).
- Nasdaq-100 tests (check 7) used fractional costs, because one QQQM share (251 USD) is more than the account.
