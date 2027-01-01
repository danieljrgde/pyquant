# Profit and loss

You bought at 100, and the price is 120. Did you earn 20? Not yet. It can still fall. A profit is **unrealized** while you hold the position, and **realized** once you close it.

:::{dropdown} The helpers of this page
```python
import pandas as pd

from pyquant import (
	Backtest,
	Bar,
	Broker,
	EventStream,
	FixedSlippage,
	FixedSpread,
	Stock,
	Strategy,
)


def make_stream(closes: list[float]) -> EventStream:
	"""Bars that open where the last one closed."""
	days = pd.bdate_range("2024-01-01", periods=len(closes))
	opens = [closes[0], *closes[:-1]]
	stream = EventStream()
	for day, open_, close in zip(days, opens, closes):
		stream.add(
			Bar(
				instrument=Stock(symbol="AAPL"),
				timestamp=day,
				open=open_,
				high=max(open_, close),
				low=min(open_, close),
				close=close,
				volume=1_000_000,
			)
		)
	return stream


def open_account(**settings: object) -> Broker:
	free = {"commission": [], "spread": FixedSpread(0), "slippage": FixedSlippage(0)}
	return Broker(cash=10_000, **free, **settings)


class ShowAccount(Strategy):
	"""Trades on the first bar, and prints the account every day."""

	def __init__(self, *, buy: float = 0, short: float = 0) -> None:
		self.quantity_to_buy = buy
		self.quantity_to_short = short

	def on_bar(self, bar: Bar) -> None:
		p = self.portfolio
		print(f"price {bar.close:>4g} | cash {p.cash:>9,.0f} | equity {p.total_equity:>7,.0f}")
		if self.broker.orders:
			return
		if self.quantity_to_buy:
			self.buy(bar.instrument, self.quantity_to_buy)
		if self.quantity_to_short:
			self.sell(bar.instrument, self.quantity_to_short)
```
:::

## From one to the other

This strategy buys 60 shares at 100, and sells 20 of them on the third day, which fill at 120:

```python
class SellSome(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 60)
		elif len(self.broker.orders) == 1 and bar.close == 120:
			self.sell(bar.instrument, 20)
		p = self.portfolio
		open_profit = sum(position.unrealized_pnl for position in p.positions.values())
		print(f"price {bar.close:g}: unrealized {open_profit:,.0f}, realized {p.realized_pnl:,.0f}")


stream = make_stream([100, 100, 120, 120, 130])
results = Backtest(SellSome(), open_account()).run(stream)
```

```text
price 100: unrealized 0, realized 0
price 100: unrealized 0, realized 0
price 120: unrealized 1,200, realized 0
price 120: unrealized 800, realized 400
price 130: unrealized 1,200, realized 400
```

- At 120, all 60 shares are 20 ahead: 1,200 unrealized.
- Selling 20 of them makes 20 × 20 = 400 real. 40 × 20 = 800 stay open.
- At 130, only the open part grows.

Together, they always add up to what you gained: 400 + 1,200 = 1,600 at the end.

## Where to find them

| | Where | Includes commission |
|---|---|---|
| Unrealized | `portfolio.positions["AAPL"].unrealized_pnl` | No |
| Realized, so far | `portfolio.realized_pnl` | Yes |
| Realized, per trade | `portfolio.closed_trades` | Yes |

## The average price

If you buy in several steps, each share counts with the average:

| You buy | at | Then `avg_entry_price` is |
|---|---|---|
| 10 | 100 | 100 |
| 30 | 120 | (10 × 100 + 30 × 120) / 40 = 115 |

Selling doesn't change it. So the order in which you sell your shares doesn't matter here. For taxes, it often does, but pyquant doesn't calculate those.

## What isn't part of a trade

Dividends, interest and borrowing fees change your cash and equity directly. The broker pays or charges them for the account, and not for a single trade. So the sum of all trades can differ from your total gain.

`portfolio.borrowing_costs` has the sum of interest and fees.

Next: [what can you still spend?](buying-power.md)
