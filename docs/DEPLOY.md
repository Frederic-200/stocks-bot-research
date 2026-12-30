# Running the paper bot

The bot is one command, run once a day after the US close. It needs no broker account: `paper` mode is a local simulation of a 100 USD whole-share account.

```bash
python -m stocks.live.runner            # one run
python -m stocks.live.runner --status   # print the state
```
Run it from the repository folder. State: `data/live/state.json`; log: `data/live/log.jsonl` (both git-ignored).

## When to run
Once per trading day, any time after 16:15 New York; before that, the current day's unfinished bar is ignored. Any scheduler works (cron, Windows Task Scheduler). Missed days are caught up on the next run (trades flagged `late`). Running twice is harmless: each bar is processed once.

The first run starts in cash and only records the newest close. The first possible trade is on the first trading day of the next month, at that day's close.

## Alerts (optional)
Set `PSTOCKS_TELEGRAM_TOKEN` and `PSTOCKS_TELEGRAM_CHAT` as environment variables. Without them, alerts are printed only. Sending through Telegram has not been tested.

## Kill switch
Create the empty file `data/live/KILL` to block all new orders (logged and alerted); delete it to resume.

## Alpaca paper account
`AlpacaPaperBroker` in `stocks/live/broker.py` is written for Alpaca's paper API (URL fixed to paper), but it is not wired into the runner and has never been run. It would read `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` from the environment.
