# Remembering past prices

One bar says little. Is 150 expensive? That depends on what the price was before. So most strategies look back.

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

## The last bars

`self.recent_bars(symbol, count)` gives you the last bars, oldest first. In `on_bar`, the current one is at the end:

```python
from pyquant import Backtest, Broker, Strategy


class ShowRecent(Strategy):
	def on_bar(self, bar: Bar) -> None:
		recent = self.recent_bars(bar.symbol, 3)
		if bar.timestamp <= prices.index[3]:
			print(bar.timestamp.date(), [b.close for b in recent])


results = Backtest(ShowRecent(), Broker(cash=10_000)).run(stream)
```

```text
2022-01-03 [99.13]
2022-01-04 [99.13, 98.93]
2022-01-05 [99.13, 98.93, 101.31]
2022-01-06 [98.93, 101.31, 102.3]
```

At the start, there are fewer bars than you asked for. **Always check the length** before you calculate with them.

## An average

Is the price above its average of the last 50 days? If so, it has been rising. This strategy holds the stock as long as that's true:

```python
from statistics import fmean


class AboveAverage(Strategy):
	def on_bar(self, bar: Bar) -> None:
		closes = [b.close for b in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return  # not enough history yet

		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > fmean(closes) and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif bar.close < fmean(closes) and held:
			self.sell(bar.instrument, held)


results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=24.25%, sharpe_ratio=0.52, max_drawdown=-27.52%, closed_trades=26)
```

```{eval-rst}
.. plot:: figures/results.py first_backtest
   :alt: Above, the price with its 50-day average and marks where the strategy traded. Below, the growth of the strategy compared with holding the stock.
```

## Other indicators

A number that you calculate from past prices is called an **indicator**. pyquant has none built in, because most are a single line:

| Indicator | What it tells you | With `recent` from `recent_bars` |
|---|---|---|
| Moving average | The usual price | `fmean(b.close for b in recent)` |
| Highest high | The top of the range | `max(b.high for b in recent)` |
| Momentum | How much it rose | `recent[-1].close / recent[0].close - 1` |
| Average volume | How actively it's traded | `fmean(b.volume for b in recent)` |
| Z-score | How unusual today's price is | `(closes[-1] - fmean(closes)) / stdev(closes)` |

If you like pandas or a library such as TA-Lib, turn the closes into a series first: `pd.Series(closes).ewm(span=12).mean()`.

```{warning}
Don't calculate indicators on the whole table before the backtest. It's easy to let the future slip in that way. Inside of the strategy, that can't happen.
```

## Remember things yourself

A strategy can keep notes in attributes of its own. This one buys after several falling days in a row, and counts how long it has held:

```python
class BuyTheDip(Strategy):
	def __init__(self, falling_days: int = 3, hold_days: int = 5) -> None:
		self.falling_days = falling_days
		self.hold_days = hold_days
		self.days_held = 0

	def on_bar(self, bar: Bar) -> None:
		held = self.portfolio.quantity_held(bar.symbol)
		if held:
			self.days_held += 1
			if self.days_held == self.hold_days:
				self.sell(bar.instrument, held)
			return

		closes = [b.close for b in self.recent_bars(bar.symbol, self.falling_days + 1)]
		is_falling = all(today < before for before, today in zip(closes, closes[1:]))
		if len(closes) > self.falling_days and is_falling:
			self.days_held = 0
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)


results = Backtest(BuyTheDip(falling_days=3), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, total: {results.total_return:.1%}")
```

```text
39 trades, total: 7.4%
```

There are two kinds of attributes in it:

- **Settings,** such as `falling_days`. Pass them to `__init__`, and you can try other values without changing the code.
- **Notes,** such as `days_held`. They change during the run.

(your-own-signals)=
## Pass in your own numbers

Maybe you have a forecast for each day, from a model that runs somewhere else. Put it into the `extra` of each bar, and read it in the strategy:

```python
prices["forecast"] = prices["close"].pct_change(20).fillna(0)  # stands for your own model

with_forecasts = EventStream()
for row in prices.itertuples():
	with_forecasts.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
			extra={"forecast": row.forecast},
		)
	)


class FollowForecast(Strategy):
	def on_bar(self, bar: Bar) -> None:
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.extra["forecast"] > 0.05 and not held:
			self.buy(bar.instrument, 50)
		elif bar.extra["forecast"] < 0 and held:
			self.sell(bar.instrument, held)


results = Backtest(FollowForecast(), Broker(cash=10_000)).run(with_forecasts)
print(f"{len(results.closed_trades)} trades, total: {results.total_return:.1%}")
```

```text
14 trades, total: 1.5%
```

The forecast of a day may only use what was known on that day. pyquant can't check that for you.

If your signals have times of their own, such as news at 14:00, [an event of your own](../events/your-own-events.md) fits better.

## Exercise

Write a strategy that buys when the close is higher than the highest high of the 20 days before, and sells when it's lower than their lowest low.

:::{dropdown} Solution
```python
class Channel(Strategy):
	def on_bar(self, bar: Bar) -> None:
		*before, today = self.recent_bars(bar.symbol, 21)
		if len(before) < 20:
			return
		held = self.portfolio.quantity_held(bar.symbol)
		if today.close > max(b.high for b in before) and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif today.close < min(b.low for b in before) and held:
			self.sell(bar.instrument, held)


results = Backtest(Channel(), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, total: {results.total_return:.1%}")
```

```text
9 trades, total: 28.0%
```

`*before, today` splits the list. Without it, you'd compare today with itself, and it could never be higher than its own high.
:::

## What you learned

- `recent_bars` looks back, and is shorter at the start.
- Indicators are a line of Python, calculated inside of the strategy.
- Settings go into `__init__`, and notes into attributes.

Next: [what happens when you run it](running-a-backtest.md).
