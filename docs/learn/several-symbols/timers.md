# Timers

To compare stocks, you need all their prices of the same moment. A {py:class}`~pyquant.Timer` is an alarm clock for that. It's an event without any content, and it comes **after** all prices with the same time:

```{mermaid}
flowchart LR
    a["Bar AAA"] --> b["Bar BBB"] --> c["Bar CCC"] --> t(["Timer"]) --> d["Next day"]
```

:::{dropdown} Load the prices of three stocks first
```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

tables = {"AAA": make_prices(1), "BBB": make_prices(3), "CCC": make_prices(5)}

stream = EventStream()
for symbol, table in tables.items():
	for row in table.itertuples():
		stream.add(
			Bar(
				instrument=Stock(symbol=symbol),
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

## Set an alarm

Add a timer to the stream, and write `on_timer`:

```python
from pyquant import Backtest, Broker, Strategy, Timer

days = tables["AAA"].index


class Compare(Strategy):
	def on_timer(self, timer: Timer) -> None:
		prices = {symbol: round(price, 2) for symbol, price in self.market.prices.items()}
		print(timer.timestamp.date(), prices)


two_alarms = EventStream()
two_alarms.add(stream)  # a stream can be added to another one
two_alarms.add([Timer(timestamp=days[0]), Timer(timestamp=days[1])])

results = Backtest(Compare(), Broker(cash=10_000)).run(two_alarms)
```

```text
2022-01-03 {'AAA': 100.53, 'BBB': 102.94, 'CCC': 98.92}
2022-01-04 {'AAA': 101.73, 'BBB': 99.36, 'CCC': 97.15}
```

Now all three prices are from the same day, each time.

## When should it ring?

You decide. Use the dates of your own data, so that holidays are right:

```python
import pandas as pd

every_day = days
every_friday = days[days.day_name() == "Friday"]
month_ends = days[days.month != (days + pd.offsets.BDay()).month]

print(len(every_day), len(every_friday), len(month_ends))
print("first month end:", month_ends[0].date())
```

```text
750 150 34
first month end: 2022-01-31
```

The last line compares the month of each day with that of the next working day. Where they differ, a month ends.

Then add one timer for each date:

```python
monthly = EventStream()
monthly.add(stream)
monthly.add(Timer(timestamp=day) for day in month_ends)
```

```{tip}
Trading rarely is often better. Each change costs money, and monthly is enough for many ideas.
```

## Alarms during the day

With minute bars, a timer can ring at any time, for example 10 minutes before the market closes, so that you don't hold anything overnight:

```python
from pyquant import Timestamp

before_close = Timer(timestamp=Timestamp("2024-01-02 15:50"))
```

## Opening hours

US stocks also trade before 9:30 and after 16:00, with few shares and strange prices. Your data may contain that time too. Tell the stream when a session starts, and your strategy only sees the ones it wants:

```python
from pyquant import Session, SessionChange


class EarlyBird(Strategy):
	tradeable_sessions = frozenset({Session.PRE_MARKET, Session.REGULAR})


opening = SessionChange(
	timestamp=Timestamp("2024-01-02 09:30"), symbol="AAPL", session=Session.REGULAR
)
```

By default, a strategy sees only the regular session. If your stream has no such events, it sees everything. Orders that are already open can also fill in other sessions.

## Exercise

Let a timer ring every Friday, and print on how many Fridays BBB was the most expensive of the three.

:::{dropdown} Solution
```python
class CountFridays(Strategy):
	def on_start(self) -> None:
		self.count = 0

	def on_timer(self, timer: Timer) -> None:
		prices = self.market.prices
		if max(prices, key=prices.get) == "BBB":
			self.count += 1

	def on_end(self) -> None:
		print(self.count, "Fridays")


weekly = EventStream()
weekly.add(stream)
weekly.add(Timer(timestamp=day) for day in every_friday)
results = Backtest(CountFridays(), Broker(cash=10_000)).run(weekly)
```

```text
138 Fridays
```
:::

## What you learned

- A `Timer` comes after all prices of its moment, and calls `on_timer`.
- Take its dates from your data.
- `SessionChange` events hide the hours that you don't want to trade.

Next: [find the best of them](ranking.md).
