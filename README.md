# stocks-bot-research

Can a small trading bot for US ETFs pass strict checks once real costs are counted? So far, no.

This is a personal research project (internal name `p-stocks`, which is why the settings start with `PSTOCKS_`). It back-tests published timing rules on a 100 USD reference account, and includes a paper-trading bot for the best of them. A sister project does the same for forex: [forex-bot-research](https://github.com/Frederic-200/forex-bot-research).

> Not financial advice. Nothing here is a recommendation to buy or sell anything.

## Status

- **Nothing passed.** Five strategies were tested in three rounds against eight fixed checks. Each failed at least one.
- **The best one** (A, a monthly trend filter) failed only the 25% worst-drop limit, with a 27.6% fall in the October 1987 crash.
- **Research is paused** since 23 November 2026, as agreed before the third round. One more round is allowed and unused.
- **Paper trading only.** The bot has run strategy A daily on simulated money since 25 November 2026, as an engineering exercise. That is far too short to say anything about results.
- **No real money.** It has never been traded, and live mode is refused in code ([docs/PRE-LIVE.md](docs/PRE-LIVE.md)).

| Round | Strategy | Yearly return | Worst drop | Checks failed |
| :--- | :--- | ---: | ---: | :--- |
| 1 | A: monthly trend filter (10 months) | 5.9% | -27.6% | 8 |
| 1 | B: dual momentum (12 months) | 7.4% | -28.2% | 4, 8 |
| 1 | C: turn of the month (3 days) | -5.4% | -93.1% | 2 to 8 |
| 2 | AV: A plus a volatility exit | 5.1% | -27.6% | 3, 4, 7, 8 |
| 3 | D: daily 200-day average | 5.4% | -30.7% | 2, 3, 5, 8 |

Buying and holding returned about 8.4% a year with a worst drop of 47.4% (1980-2026). The test periods differ by strategy: B starts in 1997 and AV in 1985. All figures are for 100 USD in whole shares, with commission, slippage and dividend withholding included. Details: [docs/RESULTS.md](docs/RESULTS.md).

## Method

1. Pick slow, low-turnover rules from published research.
2. Fix the settings and eight pass/fail checks before seeing results ([docs/CANDIDATES.md](docs/CANDIDATES.md)).
3. Test with costs. Decisions use a day's close and trade at the next day's close.
4. Keep the failures, and never loosen a check.

The plans for each step: [step 3 and round 1](docs/STEP3-PLAN.md), [round 2](docs/ROUND2-PLAN.md), [round 3](docs/ROUND3-PLAN.md).

## Known limits

- **You cannot verify the order of events from this repository.** The checks were written before the results, but this public copy is a single commit, so its history does not prove that.
- **The documents were edited for publication.** Personal details were removed; rules, thresholds and numbers were not changed.
- **Price data is not included.** It comes from Yahoo Finance through `yfinance`, which is unofficial and meant for personal use. A fresh download covers more days and may contain revised prices, so results can differ slightly from `research/`.
- **The Alpaca adapter has never been run,** and Telegram alerts have not been tested.
- Data and modelling shortcuts are listed at the end of [docs/RESULTS.md](docs/RESULTS.md).

## Run it

Used with Python 3.14.

```bash
pip install -r requirements.txt
python -m pytest -q                 # one test is skipped until price data is downloaded

python -m stocks.fetch              # download prices once into data/raw (git-ignored)
python -m stocks.run --sanity       # check the data against known facts
python -m stocks.run --round 1      # rewrites research/log.csv; also --round 2 and 3
python -m stocks.live.replay        # compare the bot with the back-test, day by day
python -m stocks.live.runner        # one paper-trading run
```

Scheduling, alerts and the kill switch: [docs/DEPLOY.md](docs/DEPLOY.md).

## Layout

```
stocks/
  fetch.py       downloads prices and the T-bill rate
  data.py        daily returns on one trading calendar
  costs.py       the two broker cost cases
  engine.py      daily simulation of one holding or cash
  candidates.py  the trading rules and their settings
  checks.py      the eight checks
  run.py         runs a round and writes the log
  live/          the paper bot, its simulated broker and the replay
research/        every test result, including the failures
docs/            checks, plans, results, pre-live gate
tests/
```

## Feedback wanted

- **Research method:** are the eight checks sound? Is any future data leaking in?
- **Cost model:** are commission, slippage, whole shares and withholding charged realistically (`stocks/costs.py`, `stocks/engine.py`)?
- **Paper bot:** can it miss, repeat or mistime a trade (`stocks/live/runner.py`)?

Please open an issue.

## License

MIT, see [LICENSE](LICENSE).
