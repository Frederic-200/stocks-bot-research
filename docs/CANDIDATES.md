# Step 2: Candidates and fixed checks (LOCKED 2026-11-23)

*Wording edited for publication; the rules, thresholds and numbers are unchanged.*

Reference account: **100 USD**. Everything below is designed for an account of that size. The checks and candidates below must not be changed after results are seen; a change needs a new dated decision made before re-testing.

## What 100 USD forces
- **One position at a time.** Splitting 100 USD across several stocks makes every per-order minimum worse. Every candidate holds one ETF (or cash) at a time.
- **Few trades.** At IBKR a 0.35 USD minimum per order is 0.35% of 100 USD each way. Ten round trips a year cost about 7% of the account, more than the stock market's long-run yearly gain. Candidates trade monthly at most, usually less.
- **ETFs, not single stocks.** One ETF spreads the risk across hundreds of companies, which 100 USD cannot do any other way.
- **The bar to beat is "do nothing".** Simply buying an S&P 500 ETF and holding it costs one order. A bot is only worth it if it beats that after costs, by giving a better return for the risk or a much smaller worst drop.

## Candidates (all from published research, rules fixed before testing)

### A. Trend filter on the S&P 500 (main candidate)
- Source: Faber, "A Quantitative Approach to Tactical Asset Allocation" (2007, updated 2013).
- Rule: at each month end, hold an S&P 500 ETF if its price is above its 10-month average; otherwise hold cash (or a short-term Treasury ETF).
- Why it fits: about 1 to 4 switches a year; aims mainly to avoid big crashes (2000-02, 2008-09) rather than to earn more.
- Settings to test (for check 5): 8, 10 and 12 months.

### B. Dual momentum (single position)
- Source: Antonacci, "Risk Premia Harvesting Through Dual Momentum" (2012).
- Rule: each month, compare the 12-month return of US stocks and non-US stocks; hold the stronger one if it beat short-term Treasuries, otherwise hold a bond ETF.
- Why it fits: always one holding, about 1 to 3 switches a year.
- Settings to test: 6, 9 and 12-month look-back.

### C. Turn of the month (cost stress test)
- Source: Lakonishok and Smidt (1988); McConnell and Xu (2008).
- Rule: hold an S&P 500 ETF from the last trading day of the month to the third trading day of the next; cash otherwise.
- Why it is included: a well-documented effect, but 12 round trips a year. It shows directly whether 100 USD can afford a rule that trades monthly. Expected to fail at IBKR costs; included so we learn that from data, not assumption.
- Settings to test: exit after 2, 3 and 4 trading days.

Known warning (McLean and Pontiff, 2016): published effects tend to weaken after publication, so check 4 tests only the years after each paper.

## Cost model (both tested; a candidate must pass under the stricter one)
| Broker case | Per order | Shares |
| :--- | :--- | :--- |
| Alpaca-like | 0 commission + 0.05% slippage/spread | Fractional |
| IBKR tiered, 100 USD account | max(0.35 USD, 0.0035 USD/share), capped at 1% + 0.05% slippage | Whole shares only (uninvested remainder stays cash) |
US dividend withholding is assumed to be 25% and is applied to dividends received.

## Checks (locked 2026-11-23 before any result)
A candidate must pass all eight, under the IBKR cost case:
1. **Long enough test:** at least 20 years of data, covering the 2000-02 and 2008-09 crashes and 2020 and 2022.
2. **Beats doing nothing:** return divided by worst drop is higher than buying and holding the S&P 500 ETF over the same period.
3. **Survives double costs:** check 2 still passes with commission and slippage doubled.
4. **Still works after publication:** check 2 still passes using only the years after the paper came out.
5. **Nearby settings agree:** all three settings pass check 2, so it is not one lucky setting.
6. **Not a few lucky trades:** still ahead of cash without its best 5% of trades.
7. **Not a clear loser elsewhere:** same rules on two other markets (Nasdaq-100 and non-US stocks ETFs) do not lose to buy-and-hold by a wide margin (return/worst-drop at least 0.8 times buy-and-hold).
8. **Worst drop fits the account:** the worst fall from a peak is no more than 25% (25 USD on 100 USD). Buy-and-hold of the S&P 500 fell about 55% in 2008-09, so this check is what a bot must buy you.

## Data (step 3)
Free daily price history for US ETFs and indexes, used offline. Source to be chosen and checked in step 3. No broker account needed.
