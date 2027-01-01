# Reacting to fills

You ask for 50 shares, but do you get them? When, and at what price? Your strategy can wait for the answer, and act on it.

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

## Two reports

The broker tells you what happened through two methods:

| Method | Called | Tells you |
|---|---|---|
| `on_fill(fill)` | For each part that you got | `quantity`, `price`, `commission`, `side` |
| `on_order_update(update)` | When an order is filled, cancelled or rejected | `status`, `reason`, `filled_quantity` |

```python
from pyquant import Backtest, Broker, Fill, OrderUpdate, Strategy


class Reporter(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if len(self.broker.orders) == 0:
			self.buy(bar.instrument, 50)
			self.buy(bar.instrument, 5_000)

	def on_fill(self, fill: Fill) -> None:
		print("fill:  ", f"{fill.quantity:g} at {fill.price:.2f}, fee {fill.commission:.2f}")

	def on_order_update(self, update: OrderUpdate) -> None:
		print("update:", update.status.value, update.reason or "")


results = Backtest(Reporter(), Broker(cash=10_000)).run(stream)
```

```text
update: REJECTED insufficient buying power: needs 496145.65 USD, 5038.54 left
fill:   50 at 99.30, fee 4.97
update: FILLED 
```

The second order was far too large, so it was refused right away. The first one filled on the next day.

## Act on what you got

In the last chapters, exits depended on the close of the day you ordered. But you bought on the next morning, maybe at another price. In `on_fill`, you know what you really paid:

```python
from pyquant import OrderSide


class ProtectedBuyer(Strategy):
	"""Buys, and protects each purchase 4% below what it paid."""

	def on_bar(self, bar: Bar) -> None:
		if not self.portfolio.positions and not self.broker.open_orders():
			self.buy(bar.instrument, 50)

	def on_fill(self, fill: Fill) -> None:
		if fill.side == OrderSide.BUY:
			self.sell(fill.instrument, fill.quantity, stop_price=fill.price * 0.96)


results = Backtest(ProtectedBuyer(), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, total {results.total_return:.1%}")
```

```text
1 trades, total 20.7%
```

Check the side, because `on_fill` is called for sales too. Otherwise, each sale would place another one.

Use `fill.quantity`, and not the 50 that you asked for. If an order [fills in parts](../trust/large-orders.md), `on_fill` is called for each part, and every part gets its own protection.

## One or the other?

| You want to | Use |
|---|---|
| Know both exits when you buy | A [bracket](brackets.md), which is simpler |
| Base the exit on the real price | `on_fill` |
| Try again after a refusal | `on_order_update` |
| Start something new after an exit | `on_fill`, with the side `SELL` |

## When exactly?

`on_fill` is called **before** `on_bar` of the same day. The fill was in the morning, and the bar is known in the evening. Your portfolio already includes the new shares. An order that you place in `on_fill` waits for the next bar. [](../../concepts/time/one-event.md) follows this step by step.

## Exercise

Write a strategy that buys 50 shares, and sells them in two halves: 25 at 5% above the price it paid, and 25 at 15% above.

:::{dropdown} Solution
```python
class TwoTargets(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)

	def on_fill(self, fill: Fill) -> None:
		if fill.side == OrderSide.BUY:
			for target in (1.05, 1.15):
				self.sell(fill.instrument, fill.quantity / 2, limit_price=fill.price * target)


results = Backtest(TwoTargets(), Broker(cash=10_000)).run(stream)
for fill in results.fills:
	print(fill.timestamp.date(), fill.side.value, f"{fill.quantity:g} at {fill.price:.2f}")
```

```text
2022-01-04 BUY 50 at 99.30
2022-03-30 SELL 25 at 104.27
2022-05-30 SELL 25 at 114.20
```
:::

## What you learned

- `on_fill` tells you what you got, and `on_order_update` what became of an order.
- In `on_fill`, you know the real price and quantity.
- Your portfolio is already up to date in both.

Next: [how many shares is right?](how-much-to-buy.md)
