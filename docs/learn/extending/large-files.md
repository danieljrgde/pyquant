# Very large files

An `EventStream` keeps all events in memory. For years of daily prices, that's nothing. But months of order books can be larger than your computer's memory.

## Read piece by piece

`run` also takes any sequence of events, one at a time. In Python, a function with `yield` does that. It reads one line, hands it over, and forgets it:

```python
import csv
from collections.abc import Iterator

from pyquant import Backtest, Bar, Broker, Stock, Strategy

aapl = Stock(symbol="AAPL")


def read_bars(path: str) -> Iterator[Bar]:
	with open(path) as file:
		for row in csv.DictReader(file):
			yield Bar(
				instrument=aapl,
				timestamp=row["date"],
				open=row["open"],
				high=row["high"],
				low=row["low"],
				close=row["close"],
				volume=row["volume"],
			)


class BuyOnce(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)


results = Backtest(BuyOnce(), Broker(cash=10_000)).run(read_bars("aapl.csv"))
print(f"{results.total_return:.1%}")
```

```text
21.0%
```

Here you have to take care of two things that the stream did for you:

- **The order.** The events must come in time order. If they don't, you get an error.
- **A new one for each run.** Once it has been read, it's empty. So call `read_bars` again for the next run.

## Merge several files

If each file is in order, `heapq.merge` combines them, and still keeps only one event of each in memory:

```python
import heapq

from pyquant import Timer, Timestamp


def every_month() -> Iterator[Timer]:
	for month in range(1, 13):
		yield Timer(timestamp=Timestamp(2022, month, 28))


merged = heapq.merge(read_bars("aapl.csv"), every_month(), key=lambda event: event.timestamp)
first_timer = next(event for event in merged if isinstance(event, Timer))
print(first_timer.timestamp.date())
```

```text
2022-01-28
```

For events with the same time, `merge` takes them in the order of its arguments. So put prices before timers, and splits, dividends and rates before prices.

## What else helps

- **Smaller steps.** Do you need each second, or are minutes enough?
- **Shorter periods.** Run each month on its own, in separate processes, if your strategy doesn't hold anything for longer.
- **Less work per event.** `on_book` may be called millions of times. Keep it short, and avoid pandas inside of it.

## Exercise

Write a generator that wraps `read_bars`, and only passes on bars from 2024.

:::{dropdown} Solution
```python
def only_2024(bars: Iterator[Bar]) -> Iterator[Bar]:
	for bar in bars:
		if bar.timestamp.year == 2024:
			yield bar


print(sum(1 for _ in only_2024(read_bars("aapl.csv"))), "bars")
```

```text
230 bars
```
:::

## What you learned

- `run` takes a generator, which needs hardly any memory.
- You're responsible for the time order.
- `heapq.merge` combines several sources.

That's the end of the course. You can now build almost anything. To look behind the scenes, read [how it works](../../concepts/big-picture.md). To look something up, use the [reference](../../reference/index.md).
