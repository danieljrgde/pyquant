# Limit and stop orders

`self.buy(aapl, 10)` is a **market order**. You surely get your shares, but you don't know the price. With one more argument, you take control:

| You want to | Write | It's called |
|---|---|---|
| Buy now | `self.buy(aapl, 10)` | Market order |
| Buy only at 98 or cheaper | `self.buy(aapl, 10, limit_price=98)` | Limit order |
| Buy once it rises to 103 | `self.buy(aapl, 10, stop_price=103)` | Stop order |

```{eval-rst}
.. plot:: figures/mechanics.py order_types
   :alt: The same six days three times. A market order buys on day 2 at the open. A limit order at 98 buys on day 3. A stop order at 103 buys on day 5.
```

All three were ordered on day 1, the blue one. Each line is a day, from its low to its high.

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

This helper places one order on the first day, and shows what became of it:

```python
from pyquant import Backtest, Broker, Strategy


class OneOrder(Strategy):
	def __init__(self, **options: object) -> None:
		self.options = options

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10, **self.options)


def try_order(**options: object) -> None:
	results = Backtest(OneOrder(**options), Broker(cash=10_000)).run(stream)
	(order,) = results.orders
	fills = [f"on {fill.timestamp.date()} at {fill.price:.2f}" for fill in results.fills]
	print(order.status.value, *fills)


print("close on the first day:", prices["close"].iloc[0])
try_order()
```

```text
close on the first day: 99.13
FILLED on 2022-01-04 at 99.30
```

## Limit: the price matters more than the trade

A limit order waits until it can get your price **or a better one**:

```python
try_order(limit_price=97)
try_order(limit_price=50)
```

```text
FILLED on 2022-01-14 at 97.00
OPEN
```

The first one waited a week and a half for its price. The second is still waiting: the stock never got that cheap. That's the deal with limits. You know what you pay, but not whether you get anything.

Limits have another advantage. You don't pay spread and slippage, because you don't insist on trading right now.

To sell, it's the other way round: `self.sell(aapl, 10, limit_price=110)` waits for 110 or more.

## Stop: wait until something happens

A stop order sleeps until the market reaches its price. Then it wakes up and becomes a market order. People use it in two ways:

**To get out before a loss grows.** The stop is *below* the price:

```py
self.sell(aapl, 10, stop_price=95)
```

**To get in once a rise is confirmed.** The stop is *above* the price:

```python
try_order(stop_price=103)
```

```text
FILLED on 2022-01-24 at 103.13
```

## Which one do I need?

Both wait for a price, so they're easy to mix up. Ask in which direction the price has to move:

| | The price falls to it | The price rises to it |
|---|---|---|
| **Buy** | Limit: "I want it cheaper" | Stop: "only if it's really rising" |
| **Sell** | Stop: "get me out" | Limit: "I want more for it" |

## A stop is no promise

After the close, a company reports bad numbers. The stock closed at 98 and opens at 90. Your stop at 95 wakes up, but nobody pays 95 anymore:

```{eval-rst}
.. plot:: figures/mechanics.py price_gap
   :alt: Four days. After the second, the price jumps down over the stop at 95, and the shares are sold at the next open of 90.
```

pyquant sells at 90, because that's what would happen. Some backtests use 95 here, and look better than they should.

You can set a worst price with a limit: `self.sell(aapl, 10, stop_price=95, limit_price=94)`. But then you may not get out at all, exactly when you need it most.

## Exercise

Write a strategy that keeps one limit order in the market to buy 50 shares at 3% below the last close. Once you own them, sell them with a limit order at 3% above what you paid. `self.portfolio.positions[symbol].avg_entry_price` is what you paid.

:::{dropdown} Solution
```python
class BuyLowSellHigh(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if self.broker.open_orders():
			return
		position = self.portfolio.positions.get(bar.symbol)
		if position is None:
			self.buy(bar.instrument, 50, limit_price=bar.close * 0.97)
		else:
			self.sell(bar.instrument, 50, limit_price=position.avg_entry_price * 1.03)


results = Backtest(BuyLowSellHigh(), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, {results.win_rate:.0%} won")
print(f"total: {results.total_return:.1%}, worst fall: {results.max_drawdown:.1%}")
```

```text
2 trades, 100% won
total: 2.7%, worst fall: -0.9%
```

Every trade wins, because it never sells at a loss. It just waits, and the worst fall shows the price of that. A win rate alone says little.
:::

## What you learned

- A limit sets the price you accept. You may get nothing.
- A stop waits for a price, and then trades at whatever there is.
- If the price jumps over a stop, you get the worse price.

Next: [a stop that moves along](trailing-stops.md).
