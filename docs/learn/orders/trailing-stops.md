# Trailing stops

You bought at 100 and placed a stop at 90. The price rises to 190. Now your stop is far away, and you could lose almost everything you gained.

A **trailing stop** solves this. It follows the price up, but never down:

```{eval-rst}
.. plot:: figures/mechanics.py trailing_stop
   :alt: A price that rises and then falls. A stepped line below it rises with each new high and stays flat otherwise, until the price falls onto it.
```

:::{dropdown} Load the prices first
```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")
prices = make_prices()

stream = EventStream()
for row in prices.itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)
```
:::

## How to place one

Say how far it stays behind, as a fraction or as an amount:

```py
self.sell(aapl, 10, trail_pct=0.10)  # 10% below the highest price
self.sell(aapl, 10, trail_amount=5)  # 5 dollars below it
```

This strategy buys once, and lets a trailing stop do the rest:

```python
from pyquant import Backtest, Broker, Strategy


class LetProfitsRun(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)
			self.sell(bar.instrument, 50, trail_pct=0.10)


results = Backtest(LetProfitsRun(), Broker(cash=10_000)).run(stream)
(trade,) = results.closed_trades
held = prices.loc[trade.opened_at : trade.closed_at]
print(f"bought at {trade.entry_price:.2f} on {trade.opened_at.date()}")
print(f"highest   {held['high'].max():.2f}")
print(f"sold at   {trade.exit_price:.2f} on {trade.closed_at.date()}")
```

```text
bought at 99.30 on 2022-01-04
highest   193.42
sold at   173.86 on 2023-03-21
```

The stop rose from about 90 to about 174. The strategy never tried to guess the top. It gave up 10% from it, and kept the rest.

## How far behind?

This is a trade-off, and there's no perfect answer:

```python
class TrailingBuyer(Strategy):
	"""Buys again whenever the trailing stop has sold."""

	def __init__(self, trail_pct: float) -> None:
		self.trail_pct = trail_pct

	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		quantity = self.portfolio.cash * 0.95 // bar.close
		self.buy(bar.instrument, quantity)
		self.sell(bar.instrument, quantity, trail_pct=self.trail_pct)


for trail_pct in (0.02, 0.05, 0.10, 0.20):
	results = Backtest(TrailingBuyer(trail_pct), Broker(cash=10_000)).run(stream)
	trades = len(results.closed_trades)
	print(f"{trail_pct:>4.0%} behind: {trades:>3} trades, total {results.total_return:>6.1%}")
```

```text
  2% behind: 186 trades, total -22.4%
  5% behind:  44 trades, total  11.1%
 10% behind:  10 trades, total  32.5%
 20% behind:   3 trades, total  35.9%
```

- **Too close,** and everyday ups and downs push you out. Each time costs money.
- **Too far,** and you give back most of a gain before you sell.

Prices that jump around more need more distance.

## For shorts

If you [sold short](../markets/short-selling.md), you fear a *rise*. Then `self.buy(aapl, 10, trail_pct=0.10)` follows the price down and buys when it rises by 10% from its lowest point.

## Exercise

Change `LetProfitsRun` so that it trails by 5 dollars instead of 10%. When does it sell?

:::{dropdown} Solution
```python
class FiveDollarsBehind(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)
			self.sell(bar.instrument, 50, trail_amount=5)


results = Backtest(FiveDollarsBehind(), Broker(cash=10_000)).run(stream)
(trade,) = results.closed_trades
print(f"sold at {trade.exit_price:.2f} on {trade.closed_at.date()}")
```

```text
sold at 97.83 on 2022-01-13
```

5 dollars are about 5% at the start. That was too close, and it missed the whole rise.
:::

## What you learned

- A trailing stop follows the price in the good direction, and stays where it is in the other.
- `trail_pct` is a fraction, and `trail_amount` an amount.
- The distance decides between selling too early and giving back too much.

Next: [plan both exits at once](brackets.md).
