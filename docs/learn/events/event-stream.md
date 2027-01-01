# The event stream

One event is not enough for a backtest. You need years of them, in the right order. An {py:class}`~pyquant.EventStream` takes care of that: you put events in, and they come out **sorted by time**.

```{mermaid}
flowchart LR
    bars["Bars"] --> stream
    dividends["Dividends"] --> stream
    timers["Timers"] --> stream
    yours["Your own events"] --> stream
    stream[["EventStream<br/><i>sorts by time</i>"]] --> backtest["Backtest"]
```

## Create a stream and fill it

A new stream is empty. Add events to it with `add`:

```python
from pyquant import Dividend, EventStream, Timer

stream = EventStream()
stream.add(Timer(timestamp="2024-02-29"))
stream.add(Dividend(timestamp="2024-02-09", symbol="AAPL", amount_per_share=0.24))
```

## Look inside

Go through a stream with a `for` loop, like a list:

```python
for event in stream:
	print(event.timestamp.date(), type(event).__name__)
```

```text
2024-02-09 Dividend
2024-02-29 Timer
```

The dividend comes first, although you added it last. **You never have to sort anything yourself.**

What you see in this loop is exactly what a backtest will see. So if a result surprises you, this is the first place to look.

## Add several at once

`add` takes one event or many. This adds an alarm for each Friday of a month:

```python
import pandas as pd

fridays = pd.date_range("2024-03-01", "2024-03-31", freq="W-FRI")
stream.add([Timer(timestamp=friday) for friday in fridays])

print(len(list(stream)), "events")
```

```text
7 events
```

## Two things at the same moment

On some days, several things happen at once. Then the stream puts them into the order that makes sense:

```python
from pyquant import Bar, Stock

aapl = Stock(symbol="AAPL")
bar = Bar(
	instrument=aapl,
	timestamp="2024-05-10",
	open=184.90,
	high=185.09,
	low=182.13,
	close=183.05,
	volume=50_759_500,
)
dividend = Dividend(timestamp="2024-05-10", symbol="AAPL", amount_per_share=0.25)
timer = Timer(timestamp="2024-05-10")

same_day = EventStream()
same_day.add([timer, bar, dividend])
print([type(event).__name__ for event in same_day])
```

```text
['Dividend', 'Bar', 'Timer']
```

1. **News about the stock first:** dividends, splits and your own events. The prices of the day already react to them.
2. **Then prices.**
3. **Timers last,** so that all prices are in when the alarm rings.

[](../../concepts/time/order-of-events.md) has the details.

## What a stream refuses

Two mistakes are so common that the stream watches out for them. The first is adding the same prices twice:

```python
same_day = EventStream()
same_day.add(bar)
try:
	same_day.add(bar)
except ValueError as error:
	print(error)
```

```text
There are two bars for AAPL at 2024-05-10 00:00:00. If you added the same bars twice, start again with a new EventStream.
```

In a notebook, this happens when you run a cell with `stream.add(...)` again. Create the stream in the same cell, and it can't happen.

The second is mixing times with and without a time zone. Nobody can say whether 9:30 in New York is before or after 14:00 *somewhere*:

```python
try:
	same_day.add(Timer(timestamp="2024-05-10 09:30-04:00"))
except ValueError as error:
	print(str(error).split(". ")[0])
```

```text
Some events have a time zone and others don't, so they can't be put in order
```

If something is wrong with one event, `add` adds none of them. So you never end up with half of your data.

## Use it again

A backtest doesn't use up a stream. Create it once, and test as many ideas on it as you like. They all see the same events.

## Exercise

Create a stream with one alarm for the last day of each month in 2024, and print the first three. `pd.date_range` with `freq="ME"` gives you the days.

:::{dropdown} Solution
```python
month_ends = EventStream()
month_ends.add(Timer(timestamp=day) for day in pd.date_range("2024-01-01", "2024-12-31", freq="ME"))

for event in list(month_ends)[:3]:
	print(event.timestamp.date())
```

```text
2024-01-31
2024-02-29
2024-03-31
```
:::

## What you learned

- An `EventStream` collects events of all kinds, and sorts them by time.
- `add` takes one event or several.
- A `for` loop shows you what a backtest will see.

Next: [fill it with years of prices](loading-your-prices.md).
