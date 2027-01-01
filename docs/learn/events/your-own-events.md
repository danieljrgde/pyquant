# Your own events

Prices are not all that moves a market. Maybe you want to trade on news, on earnings, or on what a model predicts. You can turn **anything that has a time** into an event.

## Invent one

Write a class based on {py:class}`~pyquant.Event`, and list its facts with their types:

```python
from pyquant import Event


class News(Event):
	symbol: str
	headline: str
	score: float  # from -1, very bad, to 1, very good


news = News(
	timestamp="2022-04-28 18:00",
	symbol="AAPL",
	headline="Record sales",
	score=0.8,
)
print(news.timestamp, news.headline)
```

```text
2022-04-28 18:00:00 Record sales
```

You didn't write `timestamp` in the class, because every event already has one. The rest works like the events you know, and mistakes are caught in the same way:

```python
try:
	News(timestamp="2022-04-28", symbol="AAPL", headline="Record sales", score="great")
except ValueError as error:
	print(error.errors()[0]["loc"][0], "-", error.errors()[0]["msg"])
```

```text
score - Input should be a valid number, unable to parse string as a number
```

## From a table

If the columns of your table have the same names as the facts, you don't need to write them out. `**row` passes all columns of a row by their names:

```python
import pandas as pd

table = pd.DataFrame(
	{
		"timestamp": ["2022-04-28 18:00", "2022-09-06 07:30", "2023-02-02 18:00"],
		"symbol": ["AAPL", "AAPL", "AAPL"],
		"headline": ["Record sales", "Factory stands still", "New phone sells well"],
		"score": [0.8, -0.6, 0.7],
	}
)
all_news = [News(**row) for row in table.to_dict("records")]
print(len(all_news), "events")
```

```text
3 events
```

## Together with prices

Your events go into the same stream as the prices:

```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")

stream = EventStream()
for row in make_prices().itertuples():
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
stream.add(all_news)
```

## A strategy that reacts

Now for the reward. A **strategy** is a class with one method for each kind of event. The method has the name of the event, with `on_` in front: a `Bar` arrives in `on_bar`, and your `News` in `on_news`.

This one buys on good news and sells on bad news:

```python
from pyquant import Backtest, Broker, Strategy


class TradeTheNews(Strategy):
	def on_news(self, news: News) -> None:
		held = self.portfolio.quantity_held(news.symbol)
		if news.score > 0.5 and not held:
			self.buy(Stock(symbol=news.symbol), 50)
		elif news.score < 0 and held:
			self.sell(Stock(symbol=news.symbol), held)


results = Backtest(TradeTheNews(), Broker(cash=10_000)).run(stream)
for fill in results.fills:
	print(fill.timestamp.date(), fill.side.value, f"{fill.quantity:g} at {fill.price:.2f}")
```

```text
2022-04-29 BUY 50 at 109.39
2022-09-07 SELL 50 at 154.23
2023-02-03 BUY 50 at 180.03
```

The news came on 28 April at 18:00, and the order filled on the **next** day. That's the first moment when you could have traded on it.

| The class | Its method |
|---|---|
| `News` | `on_news` |
| `EarningsReport` | `on_earnings_report` |
| Any event without a method of its own | `on_event` |

If you misspell one, such as `on_new`, the backtest stops at the start and tells you. Otherwise, your strategy would silently do nothing.

## Use the time when you could know it

This is the most important rule of this chapter. The `timestamp` is not when something *happened*, but **when you could have known about it**.

| What you have | The right time |
|---|---|
| A report about January to March, published on 28 April at 18:00 | 28 April, 18:00 |
| News with only a date | The next morning, if you don't know better |
| A forecast based on today's closing price | After the close of today |

With a date alone, your event counts as midnight, *before* the prices of that day. If the news really came in the afternoon, your strategy would know it a day too early. The result would look great, and it would be wrong.

## Use a model

The score doesn't have to come from a table. A strategy can work it out from the headline when the news arrives, with any model you like:

```python
class ReadHeadlines(Strategy):
	def on_news(self, news: News) -> None:
		if self.rate(news.headline) > 0 and not self.portfolio.positions:
			self.buy(Stock(symbol=news.symbol), 50)

	def rate(self, headline: str) -> float:
		"""Put your own model here."""
		return 1 if "record" in headline.lower() else -1


results = Backtest(ReadHeadlines(), Broker(cash=10_000)).run(stream)
print(len(results.fills), "fill")
```

```text
1 fill
```

Be careful with models that were trained on texts from *after* the news. They may already know how the story ended.

## Exercise

Create an event `Earnings` with a `symbol` and a `surprise`, which says how much better the earnings were than expected. Write a strategy that buys 10 shares if the surprise is above 0.05, and test it with one event on 27 October 2022 at 18:00.

:::{dropdown} Solution
```python
class Earnings(Event):
	symbol: str
	surprise: float


class BuySurprises(Strategy):
	def on_earnings(self, earnings: Earnings) -> None:
		if earnings.surprise > 0.05:
			self.buy(Stock(symbol=earnings.symbol), 10)


stream.add(Earnings(timestamp="2022-10-27 18:00", symbol="AAPL", surprise=0.08))

results = Backtest(BuySurprises(), Broker(cash=10_000)).run(stream)
print(results.fills[0].timestamp.date())
```

```text
2022-10-28
```

The stream still has the news in it. This strategy has no `on_news`, so it ignores them.
:::

## What you learned

- Subclass `Event` to create your own, and list its facts.
- It arrives in the method with its name: `News` in `on_news`.
- Its time is when you could have known about it.

That's the end of Part 1. You can now bring any data into pyquant. Next, learn [what a strategy can do with it](../first-strategy/reacting-to-events.md).
