# Reacting to events

A **strategy** is your plan, written as a class. You don't tell it to go through the prices. Instead, pyquant goes through them and **calls your strategy** each time something happens:

```{mermaid}
flowchart LR
    bar["A Bar"] --> on_bar["on_bar(bar)"]
    news["Your News"] --> on_news["on_news(news)"]
    timer["A Timer"] --> on_timer["on_timer(timer)"]
    subgraph strategy ["Your strategy"]
        on_bar
        on_news
        on_timer
    end
```

You saw this in the last chapter with news. Now you do it with prices.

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

## The smallest strategy

This one doesn't trade. It looks at each bar, and prints the days on which the price rose by more than 3.5%:

```python
from pyquant import Backtest, Broker, Strategy


class WatchJumps(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.close > bar.open * 1.035:
			print(bar.timestamp.date(), f"{bar.close / bar.open - 1:.1%}")


results = Backtest(WatchJumps(), Broker(cash=10_000)).run(stream)
```

```text
2022-01-24 4.2%
2022-04-28 3.5%
2022-06-24 3.8%
2023-01-10 3.9%
2023-05-30 3.7%
2023-10-13 3.5%
2023-12-27 3.8%
2024-08-30 3.9%
```

- `class WatchJumps(Strategy)` makes it a strategy. The name is up to you.
- `on_bar` is called once for every bar. The bar is passed in, with all its facts.
- The last line starts it. You'll get to know `Backtest` and `Broker` [soon](running-a-backtest.md).

## One method per event

Write only the methods you need. Everything else is ignored:

| Method | Called when |
|---|---|
| `on_bar` | A bar arrives |
| `on_trade`, `on_quote`, `on_book` | The same for more detailed data |
| `on_timer` | An alarm that you set rings |
| `on_dividend`, `on_split` | The company did something with its shares |
| `on_news` and the like | An event [of your own](../events/your-own-events.md) arrives |
| `on_fill`, `on_order_update` | Something happened to [your order](../orders/reacting-to-fills.md) |
| `on_start`, `on_end` | The backtest begins or ends |
| `on_event` | Anything arrives that has no method of its own |

`on_start` and `on_end` are handy to prepare something, and to sum up:

```python
class CountGoodDays(Strategy):
	def on_start(self) -> None:
		self.good = 0
		self.all = 0

	def on_bar(self, bar: Bar) -> None:
		self.all += 1
		if bar.close > bar.open:
			self.good += 1

	def on_end(self) -> None:
		print(f"{self.good} of {self.all} days were good")


results = Backtest(CountGoodDays(), Broker(cash=10_000)).run(stream)
```

```text
384 of 750 days were good
```

## Typing mistakes

What if you write `on_bars` instead of `on_bar`? No event would ever call it, and your strategy would do nothing. So pyquant stops right at the start:

```python
class Typo(Strategy):
	def on_bars(self, bar: Bar) -> None:
		print("never called")


try:
	Backtest(Typo(), Broker(cash=10_000)).run(stream)
except TypeError as error:
	print(str(error).split(". ")[0])
```

```text
Typo has methods that would never run: on_bars
```

## Your strategy lives in the present

In `on_bar`, you know this bar and everything before it. There's no way to ask for tomorrow's price, because it hasn't arrived yet. That's exactly how you'd trade in reality, and why you can trust the result. [](../../concepts/time/one-event.md) shows what happens around each call.

## Exercise

Write a strategy that finds the highest price of all days, and prints it with its date at the end.

:::{dropdown} Solution
```python
class FindHighest(Strategy):
	def on_start(self) -> None:
		self.best = None

	def on_bar(self, bar: Bar) -> None:
		if self.best is None or bar.high > self.best.high:
			self.best = bar

	def on_end(self) -> None:
		print(self.best.timestamp.date(), self.best.high)


results = Backtest(FindHighest(), Broker(cash=10_000)).run(stream)
```

```text
2023-02-20 193.42
```
:::

## What you learned

- A strategy is a class with a method for each kind of event.
- pyquant calls these methods in time order, and ignores what you don't write.
- Your strategy knows the present and the past, never the future.

Next: [spend some money](buying-and-selling.md).
