# Before real money (pre-live gate)

Real-money trading stays blocked until **every** box below is ticked by the owner. The code refuses `PSTOCKS_MODE=live` (`stocks/live/config.py`); unblocking it is a deliberate, reviewed code change, made only after this list is complete.

Status: **live = NO.**

## 1. Strategy
- [ ] A strategy passes all eight locked checks (`CANDIDATES.md`). **Not met:** after three rounds the best, A (monthly trend filter), fails check 8 (worst drop 27.6% vs the 25% limit). Checks are never loosened; one research round (4) remains unused.

## 2. Paper trading
- [ ] The bot has run in paper mode for at least 12 month-end decisions without a missed run or an unexplained difference from `python -m stocks.live.replay` over the same period.
- [ ] Every trade alert arrived; at least one stale-data alert was seen and understood.

## 3. Broker
- [ ] A broker is chosen that accepts the owner's country of residence for live trading. Fractional shares through the API matter a lot for a 100 USD account (see `RESULTS.md`).
- [ ] A live adapter for that broker is written, and tested end to end against its paper environment (`AlpacaPaperBroker` exists but is not wired in or tested).

## 4. Money and tax
- [ ] Tax treatment of US-listed ETF gains and dividends confirmed for the owner's country, including the dividend withholding rate (25% is assumed in the tests).
- [ ] The cost of sending money to the broker is known and acceptable.

## 5. Operations
- [ ] Kill-switch drill: create `data/live/KILL`, confirm a blocked trade is logged and alerted, remove it.
- [ ] State backup: `data/live/state.json` and `log.jsonl` copied somewhere safe weekly.
- [ ] Secrets only in environment variables, never in files in the repo.
