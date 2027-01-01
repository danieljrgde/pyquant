# Buying power

`portfolio.buying_power` is the most you can buy for right now. Without leverage, it's simply your cash. With leverage, two limits apply, and the smaller one counts:

| Limit | Question | Formula |
|---|---|---|
| Cash | How much can I still borrow? | cash + (leverage − 1) × equity |
| Margin | How much of my equity is still free? | leverage × (equity − margin used) |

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

## Worked out by hand

An account with 10,000 and a leverage of 2 buys 120 shares at 100:

```python
class ShowPower(Strategy):
	def on_bar(self, bar: Bar) -> None:
		p = self.portfolio
		print(
			f"price {bar.close:g}: equity {p.total_equity:,.0f}, margin used {p.margin_used:,.0f},"
			f" buying power {p.buying_power:,.0f}"
		)
		if not self.broker.orders:
			self.buy(bar.instrument, 120)


stream = make_stream([100, 100, 110, 90])
results = Backtest(ShowPower(), open_account(leverage=2, interest_rate=0)).run(stream)
```

```text
price 100: equity 10,000, margin used 0, buying power 20,000
price 100: equity 10,000, margin used 6,000, buying power 8,000
price 110: equity 11,200, margin used 6,600, buying power 9,200
price 90: equity 8,800, margin used 5,400, buying power 6,800
```

The second line:

- The position is worth 12,000. With a leverage of 2, half of it is margin: 6,000.
- So 10,000 − 6,000 = 4,000 of your equity are free, and with leverage, they can buy for 8,000.
- The cash gives the same: −2,000 + 1 × 10,000 = 8,000.

Then the price changes. When it rises to 110, you earn 1,200 and can buy for **more** than before. When it falls, you can buy for less. That's the danger of leverage: it invites you to buy when prices are high.

## With a short

A short puts cash into your account, but you can't spend it all. It needs margin as well, so the second limit counts. That's why there are two.

## Open orders

`buying_power` doesn't subtract your open orders. But the broker counts them when you place the next one, as [](../orders/money-checks.md) shows.

## Other currencies

`buying_power` is in your base currency. `buying_power_in(Currency.EUR)` is for something paid in euros. Without leverage, that's just the euros you have.

Next: [when the broker steps in](margin-calls.md).
