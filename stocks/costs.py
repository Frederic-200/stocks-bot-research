"""Cost cases for a 100 USD account (see docs/CANDIDATES.md).

Everything is expressed as a fraction of the account so results describe a
100 USD account at every point in history, not an account that has grown.

- "ibkr": whole shares only. The invested fraction is one share of today's
  cheapest liquid ETF for that market, divided by 100 USD; the rest sits in
  cash at 0%. Each order costs max(0.35 USD, 0.0035 USD/share) capped at 1% of
  the order, i.e. 0.35% of a 100 USD account, plus 0.05% slippage.
- "alpaca": fractional shares, fully invested, no commission, 0.05% slippage.
"""
from __future__ import annotations

from dataclasses import dataclass

ACCOUNT_USD = 100.0
SLIPPAGE = 0.0005
IBKR_MIN_COMMISSION_USD = 0.35
WITHHOLDING = 0.25

# Last close on 2026-11-20 of the cheapest liquid ETF per market (data/raw/manifest.json).
TRADEABLE_PRICE_USD = {
    "SP500": 81.27,  # SPYM
    "NONUS": 89.54,  # IEFA
    "BONDS": 96.15,  # AGG
    "EFA": 89.54,  # IEFA (same market)
    "NDX": 251.23,  # QQQM: above 100 USD, cannot be bought whole
}


@dataclass(frozen=True)
class CostCase:
    name: str
    commission: float  # per order, fraction of the account
    slippage: float  # per order, fraction of the order
    whole_shares: bool

    def order_cost(self, order_fraction: float) -> float:
        """Cost of one order, as a fraction of the account."""
        if order_fraction <= 0:
            return 0.0
        commission = min(self.commission, 0.01 * order_fraction)  # IBKR 1% cap
        return commission + self.slippage * order_fraction

    def invested_fraction(self, market: str) -> float | None:
        """Share of the account a full position can hold; None if it cannot be bought."""
        if not self.whole_shares:
            return 1.0
        price = TRADEABLE_PRICE_USD[market]
        shares = int(ACCOUNT_USD // price)
        if shares == 0:
            return None
        # leave room for the commission and slippage of the buy
        while shares > 0 and shares * price * (1 + self.slippage) + IBKR_MIN_COMMISSION_USD > ACCOUNT_USD:
            shares -= 1
        return shares * price / ACCOUNT_USD if shares else None

    def doubled(self) -> "CostCase":
        return CostCase(self.name + "_x2", self.commission * 2, self.slippage * 2, self.whole_shares)


IBKR = CostCase("ibkr", IBKR_MIN_COMMISSION_USD / ACCOUNT_USD, SLIPPAGE, True)
ALPACA = CostCase("alpaca", 0.0, SLIPPAGE, False)
