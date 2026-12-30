# Round 3 detailed plan: daily trend filter "D" (written and approved 2026-11-23; run the same day, see RESULTS.md)

*Wording edited for publication; the rules, thresholds and numbers are unchanged.*

Round 3 of at most 4. Agreed terms (2026-11-23): if D passes, it goes to paper trading only, no real money; if it fails, the research pauses and round 4 stays unused for now.

## 1. The candidate "D" (fixed now, before any result)
Sources: Brock, Lakonishok and LeBaron (1992), "Simple Technical Trading Rules and the Stochastic Properties of Stock Returns"; Siegel, *Stocks for the Long Run* (1994). Both use a 200-day moving average with a 1% band.
- **Level:** S&P 500 price index (dividends excluded, as in the papers), built from daily price changes of VFINX before 1993 and SPY after.
- **Each trading day t, after the close:**
  - if out and level >= 1.01 x average of the last N closes (including t): signal BUY;
  - if in and level <= 0.99 x that average: signal SELL;
  - otherwise no change.
- **Execution:** trade at the close of day t+1; the new holding earns returns from day t+2 (same convention as rounds 1-2).
- **Start:** in cash; the first N days build the average; the window starts on the first day the average exists.
- **Settings (check 5):** N = 150, **200 (main)**, 250; band 1% for all.
- **Publication year (check 4):** 1994 (Siegel, the later of the two), so check 4 judges 1995-01-01 to 2026-11-20.
- **Check 7 markets:** Nasdaq-100 (fractional costs, flagged; one QQQM share is more than 100 USD) and non-US stocks (IBKR), each using its own price level.

## 2. Unchanged
The eight checks and thresholds (`CANDIDATES.md`), the 25% limit, the IBKR whole-share cost case (0.35 USD per order, 0.05% slippage, one SPYM share = 81% invested), 0% on idle cash, 25% dividend withholding while holding, data files (no new download), buy-and-hold yardstick on the same window.

## 3. Changes to files
| File | Change |
| :--- | :--- |
| `stocks/candidates.py` | New `daily_trend(cal, rets, days, band=0.01, market="SP500")`; register `"D"` in `PUBLISHED` (1994), `MAIN_SETTING` (200), `SETTINGS` (150, 200, 250), `ROUNDS[3]`, `build()` |
| `stocks/run.py` | Check 7 markets for D; `--round 3` writes `research/log-round3.csv` |
| `tests/test_core.py` | New tests: band (no trade inside +/-1%), signal on day t is held from t+2, starts in cash, changing future prices does not change earlier positions |
| `docs/RESULTS.md` | New "Round 3" section |
| `README.md` | Status |

## 4. Before any code change
Commit round 2 as it stands to the local git repo (no remote, nothing pushed).

## 5. How it is verified
- `pytest -q`: the 20 existing tests plus the new ones pass.
- `--round 1` and `--round 2` reproduce `log.csv` and `log-round2.csv` byte for byte.
- Spot checks: the dates D left the market around October 1987, March 2020 and 2022; trades per year; never two trades on the same day.
- I report what could not be verified.

## 6. Undo
`git checkout -- .` back to the round 2 commit, delete `research/log-round3.csv`.

## 7. Edge cases and expectations stated before results
- Days missing for a market (holidays): the average uses the market's own trading days only.
- Price exactly on the band edge: counts as a signal (>= / <=).
- Expected weakness 1: in October 1987 the sell signal may come so late that, with next-day execution, the exit lands on or after the crash day; the rule will not be changed for it.
- Expected weakness 2: more trades than A (perhaps 3-6 round trips a year), so check 3 (double costs) may fail.
