# Step 3 detailed plan: offline back-tests (written and approved 2026-11-23; carried out, see RESULTS.md for deviations)

*Wording edited for publication; the rules, thresholds and numbers are unchanged.*

Goal: test candidates A, B and C against the eight locked checks in `CANDIDATES.md`, offline, with free data. No broker account, no money.

## 1. Environment
- New throwaway Python environment, outside the repo.
- Packages from PyPI: `yfinance` (pulls `pandas`, `numpy`, `requests`), `pytest`. Versions pinned in `requirements.txt` after install.

## 2. Data (downloaded once, kept offline)
- **Prices and dividends:** Yahoo Finance via `yfinance` (free, no key, unofficial; Yahoo's terms allow personal use, not commercial). Raw closes and dividends saved separately, so the 25% US withholding can be applied to dividends.
- **Cash return:** US 3-month Treasury bill rate (`DTB3`) from FRED as a plain CSV, no key.
- **Long-history stand-ins:** ETFs start too late for check 1 (EFA 2001, AGG 2003), so B could not cover the 2000-02 crash. Vanguard index mutual funds fill the early years: VFINX (S&P 500, 1976), VGTSX (non-US stocks, 1996), VBMFX (US bonds, 1986). ETFs (SPY, EFA, AGG, QQQ) are used from their start dates. Tickers and splice dates are written in a manifest.
- Saved to `data/raw/` as CSV plus `manifest.json` (ticker, first/last date, row count, SHA-256). The `data/` folder is excluded from the git repository.

## 3. Code (new files)
| File | What it does |
| :--- | :--- |
| `stocks/fetch.py` | Downloads the data above once; refuses to overwrite existing files unless `--refresh` is given |
| `stocks/costs.py` | The two cost cases: Alpaca-like (fractional, 0.05% slippage) and IBKR tiered (whole shares, max(0.35 USD, 0.0035/share) capped at 1%, plus 0.05%); `--double` for check 3 |
| `stocks/engine.py` | Month-by-month (and day-by-day for C) simulation of a 100 USD account holding one ETF or cash; dividends minus 25%; cash earns the T-bill rate |
| `stocks/candidates.py` | Rules A, B, C with their three settings each, plus buy-and-hold as the yardstick |
| `stocks/checks.py` | The eight locked checks, thresholds copied exactly from `CANDIDATES.md` |
| `stocks/run.py` | Runs everything, writes `research/log.csv` (one row per candidate/setting/cost case/market) and the results section of `docs/RESULTS.md` |
| `tests/` | Unit tests: cost maths, whole-share rounding, dividend withholding, no look-ahead, each check on hand-made data |

## 4. Rules for fairness (decided now, before results)
- **No look-ahead:** signals use the month-end (or day) close; the trade happens at the NEXT trading day's close.
- **Whole shares with 100 USD:** SPY now costs several hundred USD, so a 100 USD IBKR account cannot buy even one share. The IBKR case uses a cheap S&P 500 ETF priced under 100 USD. Its current price will be checked on download; history is scaled from the index's total return. If no liquid S&P 500 ETF under 100 USD exists today, the IBKR route is recorded as impossible at 100 USD and the candidate is judged under the Alpaca case, with that clearly flagged.
- **Publication dates for check 4:** A after 2007, B after 2012, C after 2008 (McConnell and Xu).
- **Check 7 markets:** Nasdaq-100 (QQQ, from 1999) and non-US stocks (VGTSX/EFA).
- Results are reported as they are. No settings, checks or candidates change after results are seen.

## 5. How it is verified
- `pytest` passes in the new environment.
- Data sanity: dates in order, no gap over 5 trading days, no zero or negative prices; manifest written.
- Known-fact check: buy-and-hold S&P 500's 2007-09 worst fall comes out at about 50-55%, and its yearly return since 1993 near published figures. If not, the engine is wrong, and I stop and report.
- I report what could not be verified (e.g. dividend data gaps).

## 6. What it does NOT touch
Any broker; any money.

## 7. Undo
Delete the new files and the Python environment.

## 8. Edge cases
- Yahoo rate limit (HTTP 429): retry a few times with a pause, then stop and report; no scraping work-arounds.
- Missing dividends or splits in a stand-in fund: flagged in the manifest and in the results.
- Turn-of-month around holidays: "trading day" means a day with a price in the data.
- Months where the rule switches into an ETF that has no data yet: the stand-in is used, and that is shown in the log.
- Python 3.14 compatibility of pandas/yfinance: if install fails, fall back to Python 3.12 if installed, else stop and report.
