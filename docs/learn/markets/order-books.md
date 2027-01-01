# Order books

A bar tells you how a day went. An **order book** tells you who wants to trade right now, and at which price:

| Buyers want | at | | at | Sellers offer |
|---|---|---|---|---|
| 300 | **99.9** | | **100.1** | 200 |
| 500 | 99.8 | | 100.2 | 400 |

The best offers, 99.9 and 100.1, are the **bid** and the **ask**. If you buy 200 shares now, you pay 100.1. If you buy 300, the last 100 cost 100.2.

## Four levels of detail

| You have | You use | Also called |
|---|---|---|
| Prices per day or minute | {py:class}`~pyquant.Bar` | Candles |
| Each single trade | {py:class}`~pyquant.Trade` | Ticks, time and sales |
| The best bid and ask | {py:class}`~pyquant.Quote` | Level 1 |
| The whole book | {py:class}`~pyquant.BookSnapshot`, {py:class}`~pyquant.BookUpdate` | Level 2 |

More detail makes the fills more realistic, but needs much more data. For strategies that hold for days, bars are enough.

## Follow a book

Send a {py:class}`~pyquant.BookSnapshot` first. After that, {py:class}`~pyquant.BookUpdate` events say only what changed. pyquant keeps the current book for you, and passes it to `on_book`:

```python
import pandas as pd

from pyquant import (
	Backtest,
	BookLevel,
	BookSnapshot,
	BookUpdate,
	Broker,
	OrderBook,
	Stock,
	Strategy,
	Timestamp,
)

aapl = Stock(symbol="AAPL")
start = Timestamp("2024-01-02 09:30")
second = pd.Timedelta(seconds=1)
events = [
	BookSnapshot(
		instrument=aapl,
		timestamp=start,
		bids=[BookLevel(99.9, 300), BookLevel(99.8, 500)],
		asks=[BookLevel(100.1, 200), BookLevel(100.2, 400)],
	),
	# The cheapest offer is gone: a size of 0 removes a level
	BookUpdate(instrument=aapl, timestamp=start + second, asks=[BookLevel(100.1, 0)]),
	BookUpdate(instrument=aapl, timestamp=start + 2 * second, bids=[BookLevel(100.0, 50)]),
]


class WatchBook(Strategy):
	def on_book(self, book: OrderBook) -> None:
		bid, ask = book.best_bid, book.best_ask
		print(f"bid {bid.price} x {bid.size:g}, ask {ask.price} x {ask.size:g}")
		if not self.broker.orders:
			self.buy(aapl, 500)


results = Backtest(WatchBook(), Broker(cash=100_000)).run(events)
print([(fill.quantity, fill.price) for fill in results.fills])
```

```text
bid 99.9 x 300, ask 100.1 x 200
bid 99.9 x 300, ask 100.2 x 400
bid 100.0 x 50, ask 100.2 x 400
[(400.0, 100.2)]
```

The order for 500 shares got only 400, because the book showed no more. The rest keeps waiting.

There are no costs for spread and slippage here. You see the real bid and ask, so nothing has to be guessed.

## A simple signal

If many more people want to buy than to sell, the price may rise soon. This is called **imbalance**:

```python
class Imbalance(Strategy):
	def on_book(self, book: OrderBook) -> None:
		bid, ask = book.best_bid, book.best_ask
		if bid is None or ask is None:
			return  # nobody is on one of the sides
		share = bid.size / (bid.size + ask.size)
		print(f"{share:.0%} of the size wants to buy")


results = Backtest(Imbalance(), Broker(cash=100_000)).run(events)
```

```text
60% of the size wants to buy
43% of the size wants to buy
11% of the size wants to buy
```

## Good to know

- **Add trades if you have them.** They move your [limit orders](../../concepts/fills/order-books.md) forward in the line.
- **Send a new snapshot after a split,** because the old orders no longer exist.
- **Files get huge.** [](../extending/large-files.md) shows how to read them piece by piece.

## Mix them

You can send several kinds for one stock, such as minute bars for your signals and quotes for the fills. Orders fill on the **most detailed** kind: books and quotes first, then trades, then bars.

Stamp each bar with the **end** of its minute then, because that's when you know it.

## Exercise

Create a {py:class}`~pyquant.Quote` with a bid of 99.9 and an ask of 100.1, each for 1,000 shares, and buy 10 in `on_quote`. Send the same quote again a second later. What do you pay?

:::{dropdown} Solution
```python
from pyquant import Quote


class BuyAtQuote(Strategy):
	def on_quote(self, quote: Quote) -> None:
		if not self.broker.orders:
			self.buy(quote.instrument, 10)


quotes = [
	Quote(
		instrument=aapl,
		timestamp=start + i * second,
		bid=99.9,
		bid_size=1_000,
		ask=100.1,
		ask_size=1_000,
	)
	for i in range(2)
]
results = Backtest(BuyAtQuote(), Broker(cash=10_000)).run(quotes)
print(results.fills[0].price)
```

```text
100.1
```

You buy at the ask, the price at which others want to sell.
:::

## What you learned

- A book shows who wants to trade now, and at which price.
- Start with a snapshot, and then send the changes.
- Large orders go through several price levels.

That's the end of Part 6. Now look at some [complete strategies](../complete-strategies/index.md).
