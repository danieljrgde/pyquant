# Buying and selling

A strategy trades with two methods: `self.buy` and `self.sell`. Both take what you want to trade, and how much of it.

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

## Buy once

This strategy buys 50 shares on the first day, and never sells:

```python
from pyquant import Backtest, Broker, Strategy


class BuyAndHold(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)


results = Backtest(BuyAndHold(), Broker(cash=10_000)).run(stream)
(fill,) = results.fills
print(f"got {fill.quantity:g} shares on {fill.timestamp.date()} at {fill.price:.2f}")
```

```text
got 50 shares on 2022-01-04 at 99.30
```

`self.broker.orders` is the list of all orders so far. As long as it's empty, the strategy hasn't bought yet. Without this check, it would buy 50 more each day, until the money is gone.

## An order isn't a purchase yet

The first bar is from 3 January, but you got the shares on **4 January**. Here's why:

```{mermaid}
%%{init: {'sequence': {'actorMargin': 260}}}%%
sequenceDiagram
    participant Strategy
    participant Broker
    Note over Strategy,Broker: 3 January, after the close
    Strategy->>Broker: buy 50
    Broker-->>Strategy: I'll try (an order)
    Note over Strategy,Broker: 4 January, at the open
    Broker-->>Strategy: done, at 99.30 (a fill)
```

You know the bar only when the day is over, and then the market has closed. So the order waits for the next morning. pyquant tells the two apart:

- An **order** is what you ask for.
- A **fill** is what you get. It has a time, a price and a quantity.

The price is a little above the open of 99.18, because trading costs something. [Part 4](../trust/costs.md) explains what.

## Look at what you own

`self.portfolio` is your account statement. Before you sell, you need to know what you have:

| | |
|---|---|
| `self.portfolio.quantity_held("AAPL")` | How many shares you have, 0 if none |
| `self.portfolio.cash` | The money in your account |
| `self.portfolio.total_equity` | What everything is worth together |
| `self.portfolio.positions` | All you hold, by symbol |

## Buy and sell

Some people say that stocks do well in the middle of the week. This strategy orders on Mondays and sells on Thursdays:

```python
class MiddleOfTheWeek(Strategy):
	def on_bar(self, bar: Bar) -> None:
		day = bar.timestamp.day_name()
		held = self.portfolio.quantity_held(bar.symbol)
		if day == "Monday" and not held:
			self.buy(bar.instrument, 50)
		elif day == "Thursday" and held:
			self.sell(bar.instrument, held)


results = Backtest(MiddleOfTheWeek(), Broker(cash=10_000)).run(stream)
for fill in results.fills[:4]:
	print(fill.timestamp.strftime("%a %d %b"), fill.side.value, f"at {fill.price:.2f}")
print(f"total: {results.total_return:.1%}")
```

```text
Tue 04 Jan BUY at 99.30
Fri 07 Jan SELL at 102.25
Tue 11 Jan BUY at 100.28
Fri 14 Jan SELL at 97.35
total: -27.4%
```

The orders fill one day later each time: on Tuesday and on Friday. `self.sell(bar.instrument, held)` sells everything you have.

So much for that advice. It lost money, and now you know it without having paid for it. That's what backtests are for.

## Spend all you have

Usually, you don't want 50 shares, but as many as you can pay. Divide your cash by the price. `//` rounds down to whole shares:

```python
class AllIn(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			quantity = self.portfolio.cash * 0.98 // bar.close
			self.buy(bar.instrument, quantity)


results = Backtest(AllIn(), Broker(cash=10_000)).run(stream)
print(f"bought {results.fills[0].quantity:g}, total: {results.total_return:.1%}")
```

```text
bought 98, total: 41.1%
```

Why only 98%? The order fills tomorrow, and the price may be higher then. The other 2% are for that, and for the costs.

## When you ask for too much

An order that you can't pay isn't an error. The broker refuses it, and your strategy goes on:

```python
class TooMuch(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			order = self.buy(bar.instrument, 1_000)
			print(order.status.value, "-", order.status_reason)


results = Backtest(TooMuch(), Broker(cash=10_000)).run(stream)
```

```text
REJECTED - insufficient buying power: needs 99229.13 USD, 10000.00 left
```

Both methods return the order, so you can look at what became of it. If a strategy doesn't trade, this is the first thing to check. [](../../troubleshooting.md) lists all reasons.

## Don't order twice

Between an order and its fill, you hold nothing yet. If your rule is true again in the meantime, you'd order a second time. With market orders on daily bars that's rare, but it will happen with [orders that wait](../orders/limit-and-stop.md). So get used to this check:

```python
class Careful(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return  # holding something already, or about to
		self.buy(bar.instrument, 20)
```

## Exercise

Write a strategy that buys 50 shares after a day on which the price fell by more than 2%, and sells them after the next day on which it rose.

:::{dropdown} Solution
```python
class BuyFear(Strategy):
	def on_bar(self, bar: Bar) -> None:
		held = self.portfolio.quantity_held(bar.symbol)
		if not held and bar.close < bar.open * 0.98:
			self.buy(bar.instrument, 50)
		elif held and bar.close > bar.open:
			self.sell(bar.instrument, held)


results = Backtest(BuyFear(), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, total: {results.total_return:.1%}")
```

```text
53 trades, total: 2.1%
```
:::

## What you learned

- `self.buy` and `self.sell` place an order. It fills on a later event.
- `self.portfolio` knows what you own.
- Leave some cash for costs, and check for open orders before you place another.

Next: [decide with more than one day](remembering-prices.md).
