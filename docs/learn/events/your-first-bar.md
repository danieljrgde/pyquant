# Your first bar

A stock trades thousands of times per day. Most strategies don't need every single price. A **bar** sums up a day, or any other period, in five numbers:

```{eval-rst}
.. plot:: figures/timeline.py price_to_bar
   :alt: On the left, the price for each minute of a day, with the first, highest, lowest and last price marked. On the right, the same four prices as one bar.
```

| Number | What it is |
|---|---|
| `open` | The first price |
| `high` | The highest price |
| `low` | The lowest price |
| `close` | The last price |
| `volume` | How many shares were traded |

## First, the stock

A price needs to belong to something. What you can trade is called an **instrument**, and a stock is one of them:

```python
from pyquant import Stock

aapl = Stock(symbol="AAPL")
print(aapl.symbol, aapl.currency.value)
```

```text
AAPL USD
```

The **symbol** is the short name of the stock. pyquant uses it to know what belongs together, so each stock needs its own. Prices are in US dollars unless you say otherwise.

This only *describes* the stock. It doesn't download anything, and you don't own any shares yet.

## Then, the bar

Now you have all you need. This is Apple on 2 January 2024:

```python
from pyquant import Bar

bar = Bar(
	instrument=aapl,
	timestamp="2024-01-02",
	open=187.15,
	high=188.44,
	low=183.89,
	close=185.64,
	volume=82_488_700,
)

print(bar.symbol, bar.close)
print(f"{bar.close - bar.open:.2f}")
```

```text
AAPL 185.64
-1.51
```

The stock opened at 187.15 and closed at 185.64, so it lost 1.51 dollars during the day.

A bar is an event, like the timer and the dividend before. So it has a `timestamp`, too. The fact that a bar is about one instrument makes it a *market event*: your orders can fill on it.

## When does a bar happen?

A day is a period, but an event is a moment. Which moment is it? **The one when you know the bar**, and that's the end of the period. During the day, nobody knows yet what the high will be.

| Your bars are | The timestamp |
|---|---|
| Daily | The date is enough: `"2024-01-02"` |
| Shorter, such as from 9:30 to 9:35 | The end: `"2024-01-02 09:35"` |

pyquant understands a bar with only a date as "this day, once it's over". [](../../concepts/time/no-look-ahead.md) explains why this is so important.

## A bar has to make sense

The highest price can't be lower than the close. If your data says so, it's broken, and you want to know:

```python
try:
	Bar(
		instrument=aapl,
		timestamp="2024-01-02",
		open=187.15,
		high=185.00,  # lower than the open
		low=183.89,
		close=184.64,
		volume=82_488_700,
	)
except ValueError as error:
	print(error.errors()[0]["msg"])
```

```text
Value error, open and close must lie between low and high.
```

## What a bar doesn't tell you

- **The order of things.** You can't see whether the high or the low came first. So pyquant assumes [the worse one for you](../../concepts/fills/which-price.md) when it matters.
- **The spread.** In reality you buy a little higher and sell a little lower than these prices. pyquant [estimates that](../../concepts/fills/index.md).

If you have more detailed data, use {py:class}`~pyquant.Trade` for single trades and {py:class}`~pyquant.Quote` for the best offers. They work in the same way.

## Exercise

On 3 January, Apple opened at 184.22, went up to 185.88 and down to 183.43, and closed at 184.25. 58,414,500 shares were traded. Create the bar. How far apart are the high and the low?

:::{dropdown} Solution
```python
next_bar = Bar(
	instrument=aapl,
	timestamp="2024-01-03",
	open=184.22,
	high=185.88,
	low=183.43,
	close=184.25,
	volume=58_414_500,
)
print(f"{next_bar.high - next_bar.low:.2f}")
```

```text
2.45
```
:::

## What you learned

- An instrument describes what you trade. Its symbol connects everything that belongs to it.
- A bar sums up a period: open, high, low, close and volume.
- It happens when the period ends, because only then do you know it.

Next: [collect many of them](event-stream.md).
