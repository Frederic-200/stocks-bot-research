# Round 2 detailed plan: trend filter + volatility exit (written and approved 2026-11-23; run the same day, see RESULTS.md)

*Wording edited for publication; the rules, thresholds and numbers are unchanged.*

Round limit (decided 2026-11-23): at most 3 more rounds after round 1 (rounds 2, 3, 4). If nothing passes by round 4, research stops; the checks are never loosened.

## 1. The candidate "AV" (fixed now, before any result)
At each month end m, using only data up to and including m:
1. **Trend (A's rule, unchanged):** S&P 500 total-return level above its 10-month average of month-end levels.
2. **Volatility (Moreira and Muir, 2017, "Volatility-Managed Portfolios"):**
   - RV(m) = variance of the S&P 500's daily total returns within month m.
   - The paper's position weight is w = c / RV(m). The paper picks c so the managed portfolio has the same average risk as buy-and-hold: c = sqrt(mean(RV) / mean(1/RV)). The paper computes this over its whole sample (look-ahead), so here c is computed from **past months only** (all months up to and including m).
   - Warm-up: c needs at least 60 past months, so the first decision is about 5 years after the data starts (S&P: early 1985).
   - Whole shares mean all-in or all-out: the rule counts as "volatility OK" when w >= threshold.
3. Hold the S&P 500 next month if trend AND volatility are OK; otherwise cash. Trade at the next trading day's close (same as round 1).

**Settings (for check 5):** threshold 0.4, **0.5 (main)**, 0.6. Trend look-back stays at 10 months.
**Publication year for check 4:** 2017, so check 4 judges 2018-01-01 to 2026-11-20 only.
**Check 7 markets:** same as A: Nasdaq-100 (fractional costs, flagged, because one QQQM share costs more than 100 USD) and non-US stocks (IBKR). Volatility is measured on the market being traded.

## 2. Unchanged
The eight checks and thresholds in `CANDIDATES.md`, the 25% worst-drop limit, the judged IBKR whole-share cost case, 0% on idle cash, data files (no new download), buy-and-hold yardstick on the same window.

## 3. Changes to files
| File | Change |
| :--- | :--- |
| `stocks/candidates.py` | New `trend_vol(cal, rets, threshold, months=10, market="SP500")`; register `"AV"` in `PUBLISHED` (2017), `MAIN_SETTING` (0.5), `SETTINGS` (0.4, 0.5, 0.6), `build()` |
| `stocks/run.py` | `--round 1` (A, B, C; writes `research/log.csv` exactly as before) and `--round 2` (AV; writes `research/log-round2.csv`); check 7 markets for AV; settings printed as decimals |
| `tests/test_core.py` | New tests: RV uses only the month's own days; c uses only past months (changing later data does not change earlier decisions); no decision before 60 months; w >= threshold logic; AV is never in when A is out |
| `docs/RESULTS.md` | New "Round 2" section with the same table and plain-language verdict |
| `README.md` | Status |

## 4. Before any code change
Commit round 1 as it stands to the local git repo (no remote, nothing pushed), so the round 1 evidence is fixed and the round 2 changes show up as a clean diff.

## 5. How it is verified
- `pytest -q`: the existing 16 tests plus the new ones pass.
- `python -m stocks.run --round 1` reproduces `research/log.csv` byte for byte (proves round 2 did not change round 1).
- `python -m stocks.run --sanity` unchanged.
- Spot check: list AV's out-of-market months and confirm they are high-volatility months (e.g. late 2008) and that it is never in the market while A is out.
- I will report what could not be verified.

## 6. Undo
`git checkout -- .` back to the round 1 commit, and delete `research/log-round2.csv` and the `ROUND2-PLAN.md`/results section. No data is touched.

## 7. Edge cases
- Months with very few trading days (the first month in the data): RV needs at least 10 daily returns, otherwise that month is skipped for c and the previous decision stands.
- RV = 0 (impossible with real data, guarded anyway): treated as volatility OK.
- Market data starting mid-month (Nasdaq-100, non-US): the partial first month is excluded.
- Expected weakness, stated before results: a monthly rule probably still cannot avoid the October 1987 crash (September 1987 was calm), so check 8 may fail again; the guard will not be adjusted for it.
