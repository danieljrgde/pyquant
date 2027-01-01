# Why you can't see the future

The most common mistake in backtesting is using information that you wouldn't have had yet. It's called {term}`look-ahead bias`. It doesn't cause an error. It only makes the result look wonderful.

## How wrong it can get

Here's a simple idea, tested on a whole table at once: own the stock on each day when it rises.

```python
from sample_data import make_prices

prices = make_prices()
returns = prices["close"].pct_change()
rises = prices["close"] > prices["open"]

cheating = (1 + returns[rises]).prod()
honest = (1 + returns[rises.shift(1, fill_value=False)]).prod()

print(f"On the same day: 100 becomes {100 * cheating:,.0f}")
print(f"On the next day: 100 becomes {100 * honest:,.0f}")
```

```text
On the same day: 100 becomes 7,339
On the next day: 100 becomes 95
```

```{eval-rst}
.. plot:: figures/timeline.py one_day_late
   :alt: Two lines that start together. The one that uses the future rises steeply, and the honest one stays close to where it began.
```

The only difference is `shift(1)`. Whether a day rises is known at its close, but the first version already owned the stock in the morning. Forget that one word, and you seem to have found a money machine.

## The rule

pyquant prevents this with one rule:

> **An order can fill only on data that is later than the moment it was placed.**

"Later" is strict. An event with the same timestamp isn't later. If your strategy decides after Tuesday's close, it gets Wednesday's open.

## When a bar counts as known

For the rule to work, the timestamp of a bar has to be the moment when you **know** it. That's the end of its period:

| Your bars | The right timestamp |
|---|---|
| Daily | The date is enough |
| From 9:30 to 9:35 | 9:35 |

Some data providers use the start instead. Then your strategy would see each bar five minutes too early. Shift them first:

```python
import pandas as pd

five_minutes = pd.Timedelta(minutes=5)
intraday = pd.DataFrame(
	{"close": [100.0, 101.0]}, index=pd.to_datetime(["2024-01-02 09:30", "2024-01-02 09:35"])
)
intraday.index += five_minutes
print(intraday.index[0])
```

```text
2024-01-02 09:35:00
```

To find out what yours do, look at the first bar of a day. If it says 9:30, it's the start, because the market opens only then.

## Orders in the middle of a bar

What if news arrives at 14:00, and your bar runs until 16:00? The bar is later than the order. But its open was in the morning, and its high and low may have been, too. So only its **close** can fill the order:

```{eval-rst}
.. plot:: figures/timeline.py running_bar
   :alt: The price of a day. The part before 14:00 is shaded and can't be used. The order from 14:00 fills at the close.
```

Here is such a day in code. The function plays three days with news on the second, and tells you where the order filled:

```python
from pyquant import Backtest, Bar, Broker, Event, EventStream, FixedSlippage, FixedSpread
from pyquant import Stock, Strategy

aapl = Stock(symbol="AAPL")


class News(Event):
	headline: str


class BuyNews(Strategy):
	def on_news(self, news: News) -> None:
		self.buy(aapl, 10)


def find_fill(bar_times: list[str]) -> str:
	"""Say when and where an order on news from 2 January, 14:00, fills."""
	stream = EventStream()
	stream.add(News(timestamp="2024-01-02 14:00", headline="Record sales"))
	for time, open_, close in zip(bar_times, [100, 110, 120], [105, 115, 125]):
		stream.add(
			Bar(
				instrument=aapl,
				timestamp=time,
				open=open_,
				high=close,
				low=open_,
				close=close,
				volume=1_000_000,
			)
		)
	no_costs = Broker(cash=10_000, commission=[], spread=FixedSpread(0), slippage=FixedSlippage(0))
	(fill,) = Backtest(BuyNews(), no_costs).run(stream).fills
	return f"{fill.timestamp} at {fill.price:g}"


print(find_fill(["2024-01-01 16:00", "2024-01-02 16:00", "2024-01-03 16:00"]))
```

```text
2024-01-02 16:00:00 at 115
```

The bar of 2 January opened at 110 and closed at 115. The order got 115.

## Daily bars and the news

Most daily data has only a date. Such a bar counts as midnight, so it comes *before* the news of that day, although it holds the close. Is that a problem? Look at where the same order fills:

```python
print(find_fill(["2024-01-01", "2024-01-02", "2024-01-03"]))
```

```text
2024-01-03 00:00:00 at 120
```

It fills at the **next open**. That's the first price after the whole day, so it's fair, whatever your strategy knew. If the news came early in the morning, it's even careful: in reality you could have traded sooner.

| Your bars are stamped | An order on news from 14:00 fills at |
|---|---|
| With the date, as most daily data is | The open of the next day |
| With the close, such as 16:00 | The close of the same day |

Both are honest. Just use the same kind for all of your data.

## Where pyquant can't protect you

The rule is about orders. It can't know whether the **data** you pass in contains something from the future:

- **Numbers calculated over the whole table,** such as the average or the highest price of all years. Calculate inside of the strategy with `recent_bars`, and you're safe.
- **Your own events with a time that's too early.** Use [when you could have known it](../../learn/events/your-own-events.md#use-the-time-when-you-could-know-it).
- **Models that were trained on later data.** They remember what happened.
- **Lists of stocks made today.** Companies that failed are missing from them.

[](../../learn/trust/common-traps.md) shows how to avoid these, and other ways to fool yourself.

## A quick test

If you're not sure, run your strategy on the first half of your data, and then on all of it. The trades in the first half have to be the same. If they aren't, something knew the future.
