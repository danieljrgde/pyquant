# Waiting and cancelling

A limit order from January may still be waiting in June. Do you still want it then? Probably not.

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

## Cancel an order

Keep the order that `buy` returns, and cancel it when you've changed your mind:

```python
from pyquant import Backtest, Broker, Strategy


class WaitFiveDays(Strategy):
	def on_start(self) -> None:
		self.days = 0

	def on_bar(self, bar: Bar) -> None:
		self.days += 1
		if self.days == 1:
			self.order = self.buy(bar.instrument, 50, limit_price=90)
		elif self.days == 6:
			self.cancel(self.order)
			print(bar.timestamp.date(), self.order.status.value)


results = Backtest(WaitFiveDays(), Broker(cash=10_000)).run(stream)
```

```text
2022-01-10 CANCELLED
```

## Change an order

You can't change an order that's already waiting. Cancel it, and place a new one. This strategy keeps its limit close to the price:

```python
class FollowPrice(Strategy):
	"""Keeps one limit order 1% below the price."""

	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions:
			return
		for order in self.broker.open_orders(bar.symbol):
			self.cancel(order)
		self.buy(bar.instrument, 10, limit_price=bar.close * 0.99)


results = Backtest(FollowPrice(), Broker(cash=10_000)).run(stream)
print(results.orders_table["status"].value_counts().to_dict())
```

```text
{'CANCELLED': 3, 'FILLED': 1}
```

`self.broker.open_orders(symbol)` lists what's still waiting. Without a symbol, it lists everything.

## Let it end by itself

With `time_in_force`, you say how long an order may wait when you place it:

| Value | The order waits |
|---|---|
| `TimeInForce.GTC`, "good till cancelled" | Until it fills or you cancel it. This is the default |
| `TimeInForce.DAY` | Until the end of the next trading day |
| `TimeInForce.GTD`, "good till date" | Until the end of its `expiry` date |
| `TimeInForce.IOC`, "immediate or cancel" | Not at all: it takes what it can get at once |
| `TimeInForce.FOK`, "fill or kill" | Not at all: everything at once, or nothing |

```python
from datetime import date

from pyquant import TimeInForce


class OneOrder(Strategy):
	def __init__(self, **options: object) -> None:
		self.options = options

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10, **self.options)


for options in (
	{"limit_price": 90, "time_in_force": TimeInForce.DAY},
	{"limit_price": 90, "time_in_force": TimeInForce.GTD, "expiry": date(2022, 1, 31)},
	{"limit_price": 120, "time_in_force": TimeInForce.FOK},
):
	results = Backtest(OneOrder(**options), Broker(cash=10_000)).run(stream)
	(order,) = results.orders
	print(order.status.value, "-", order.status_reason)
```

```text
CANCELLED - expired (DAY)
CANCELLED - expired (GTD)
FILLED - None
```

The last one filled at once, so there's no reason to give.

`DAY` counts the day of the next event. If you place it after today's close, as you do with daily bars, it's good for all of tomorrow.

With a stop price, `IOC` and `FOK` wait until the price gets there. Only then it's now or never.

## Which orders get filled?

When several orders wait for the same stock, older ones go first. That only matters if there isn't enough [volume](../trust/large-orders.md) or money for all of them.

Waiting buy orders also **reserve their cost**. Two orders for 6,000 dollars each don't fit into an account with 10,000, even if none of them has filled yet. Cancel the first to free its money.

## Exercise

Write a strategy that places a limit order 2% below the close each Monday, and lets it wait until the end of the week. `bar.timestamp + pd.Timedelta(days=4)` is the Friday.

:::{dropdown} Solution
```python
import pandas as pd


class WeeklyBid(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.timestamp.day_name() == "Monday":
			friday = bar.timestamp + pd.Timedelta(days=4)
			self.buy(
				bar.instrument,
				1,
				limit_price=bar.close * 0.98,
				time_in_force=TimeInForce.GTD,
				expiry=friday.date(),
			)


results = Backtest(WeeklyBid(), Broker(cash=100_000)).run(stream)
print(results.orders_table["status"].value_counts().to_dict())
```

```text
{'CANCELLED': 93, 'FILLED': 57}
```
:::

## What you learned

- `self.cancel(order)` stops an order. To change one, cancel and place it again.
- `time_in_force` ends an order by itself.
- Waiting orders reserve money.

Next: [know what you really got](reacting-to-fills.md).
