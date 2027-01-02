# Which event comes first

An {py:class}`~pyquant.EventStream` sorts by time. That's simple as long as all times are different. With daily data they aren't: 50 stocks have 50 bars with the same date, and maybe a split on top.

## At the same moment

pyquant sorts events with the same timestamp into three groups:

```{mermaid}
flowchart LR
    first["1: Splits, dividends,<br/>exchange rates, sessions,<br/>your own events"] --> second["2: Bars, trades,<br/>quotes, books"] --> third["3: Timers"] --> last["4: Interest, equity,<br/>margin check"]
```

Each place has a reason:

| Group | Why it's there |
|---|---|
| **1. Splits, dividends and the like** | The prices next to them already include them. After a split of 2 for 1, the new price is half. If the price came first, your shares would seem to lose half of their value |
| **2. Prices** | They fill your orders, and give your positions a new value |
| **3. Timers** | When an alarm rings, all prices are in. So `on_timer` is the place to [compare several stocks](../../learn/several-symbols/timers.md) |
| **4. The end of the moment** | Not an event, but the broker's work once a day's prices are complete |

Within a group, events keep the order in which you added them.

## See it for yourself

Here, everything is added in the wrong order on purpose:

```python
from pyquant import Bar, EventStream, Split, Stock, Timer


def make_bar(symbol: str, day: str, price: float) -> Bar:
	return Bar(
		instrument=Stock(symbol=symbol),
		timestamp=day,
		open=price,
		high=price,
		low=price,
		close=price,
		volume=1_000_000,
	)


stream = EventStream()
stream.add(Timer(timestamp="2024-01-03"))
stream.add([make_bar("AAA", "2024-01-03", 50), make_bar("BBB", "2024-01-03", 20)])
stream.add(Split(timestamp="2024-01-03", symbol="AAA", ratio=2))
stream.add([make_bar("AAA", "2024-01-02", 100), make_bar("BBB", "2024-01-02", 20)])

for event in stream:
	print(event.timestamp.date(), type(event).__name__, getattr(event, "symbol", ""))
```

```text
2024-01-02 Bar AAA
2024-01-02 Bar BBB
2024-01-03 Split AAA
2024-01-03 Bar AAA
2024-01-03 Bar BBB
2024-01-03 Timer 
```

## What this means for `on_bar`

The bars of one day arrive one after the other. When `on_bar` runs for AAA, BBB still has **yesterday's price**. That's fine if each stock stands for itself. If you compare them, wait for a timer.

An order doesn't get an advantage from this. If you place one for BBB while AAA's bar is shown, it can't fill on BBB's bar of the same day, although that comes later in the stream. It has the same timestamp, so it isn't *later*.

Cancelling follows the same rule. If you cancel an order for BBB while AAA's bar is shown, BBB's bar of the same day can still fill it. In reality that bar opened in the morning, long before you saw AAA's close. If nothing fills it, the order is cancelled once the moment ends.

## Why equity is recorded at the end

Imagine you own AAA and are short BBB, and both rise by 5%. Your gain and loss cancel out. But after AAA's bar, and before BBB's, it looks like a large gain. In the other order, it looks like a large loss, and could even cause a margin call.

So the broker waits for all prices of a moment. Only then does it record your equity, charge interest, and check your margin. Your equity curve has one point per moment with prices. News alone adds none. If an order from `on_start` fills in the very first moment, the curve also gets a point for your starting money, dated a day earlier.

## Dates and times together

A date without a time counts as midnight, when the day starts:

| Timestamp | Comes |
|---|---|
| `2024-01-03` | First, at 00:00 |
| `2024-01-03 09:35` | After it |
| `2024-01-03 18:00` | After that |

So a daily bar with only a date comes *before* everything else on that day, although it holds the close. [](no-look-ahead.md#daily-bars-and-the-news) explains why this is still fair.

Don't mix times with and without a time zone. The stream refuses that, because the two can't be compared.

## Without a stream

`Backtest.run` also takes a list or a generator, which helps with [files too large for memory](../../learn/extending/large-files.md). Those have to be in time order already, or the run stops with an error. Events of the same moment are still put into the three groups.

Next: [what happens with each of them](one-event.md).
