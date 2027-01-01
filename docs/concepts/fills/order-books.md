# Fills on order books

With quotes and [order books](../../learn/markets/order-books.md), nothing has to be estimated. Your orders take the shares that the data shows.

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

## A market order eats through the book

Say these are the offers, and you buy 500:

| Sellers offer | at | You take |
|---|---|---|
| 200 | 100.1 | 200 |
| 400 | 100.2 | 300 |

You pay the average, (200 × 100.1 + 300 × 100.2) / 500 = 100.16. If the book doesn't show enough, the rest waits.

**What you took is gone.** Another order of yours can't take the same shares, until the data shows a new size at that price.

## A limit order waits in line

A limit order first takes what it can get. The rest joins the **line** at its price. At an exchange, whoever came first gets served first, so you stand behind the shares that are already there.

Someone else wants to buy 100 at 99.90 already, and you add 50:

```python
import pandas as pd

from pyquant import Backtest, Broker, Quote, Strategy, Timestamp, Trade

second = pd.Timedelta(seconds=1)
start = Timestamp("2024-01-02 09:30")


def quote(after: int) -> Quote:
	return Quote(
		instrument=aapl,
		timestamp=start + after * second,
		bid=99.9,
		bid_size=100,
		ask=100.1,
		ask_size=100,
	)


def trade(after: int, size: float) -> Trade:
	return Trade(instrument=aapl, timestamp=start + after * second, price=99.9, size=size)


class JoinLine(Strategy):
	def on_quote(self, quote: Quote) -> None:
		if not self.broker.orders:
			self.order = self.buy(aapl, 50, limit_price=99.9)

	def on_trade(self, trade: Trade) -> None:
		before, filled = self.order.queue_ahead, self.order.filled_quantity
		print(f"{trade.size:g} traded: {before:g} still before me, {filled:g} filled")


results = Backtest(JoinLine(), Broker(cash=10_000)).run(
	[quote(0), quote(1), trade(2, 80), trade(3, 40), trade(4, 60)]
)
```

```text
80 traded: 20 still before me, 0 filled
40 traded: 0 still before me, 20 filled
60 traded: 0 still before me, 50 filled
```

| Trade | Goes to those before you | Goes to you | Left before you |
|---|---|---|---|
| 80 | 80 | 0 | 20 |
| 40 | 20 | 20 | 0 |
| 60 | 0 | 30, all you still wanted | 0 |

`order.queue_ahead` tells you how many shares are still before you.

## Why you need trades

Only a trade moves the line. If your data has no {py:class}`~pyquant.Trade` events, pyquant can't know that it moved. Then your limit order fills only once the other side reaches its price. That's stricter than reality.

Next: [what all this does to your account](../account/index.md).
