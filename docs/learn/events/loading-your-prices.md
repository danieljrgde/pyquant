# Loading your prices

You won't type in every bar by hand. Prices come as a **table**, with one row per day. In this chapter, you turn each row into a bar.

```{mermaid}
flowchart LR
    source[("A file, a website<br/>or a database")] --> table["A table<br/><i>one row per day</i>"]
    table -->|"for each row"| bar["Bar"] --> stream[["EventStream"]]
```

## The table

`make_prices` from the sample data gives you a table with made-up prices, as a file would:

```python
from sample_data import make_prices

prices = make_prices()
print(prices.head(3))
```

```text
             open    high    low   close   volume
date                                             
2022-01-03  99.02   99.41  98.68   99.13  4542109
2022-01-04  99.18   99.85  98.72   98.93  2353954
2022-01-05  99.00  101.45  98.72  101.31  4936412
```

## One bar for each row

`itertuples` goes through the rows of a table. Each `row` has the columns as its facts, and `row.Index` is what's on the far left, here the date:

```python
from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")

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

bars = list(stream)
print(len(bars), "bars, from", bars[0].timestamp.date(), "to", bars[-1].timestamp.date())
```

```text
750 bars, from 2022-01-03 to 2024-11-15
```

Read it line by line: **on the left are the names that pyquant uses, and on the right the columns of your table.** That's all you need to change for other data.

## From a CSV file

When you read a file, the date is usually a column like any other. So it's `row.date` instead of `row.Index`:

```python
import pandas as pd

prices = pd.read_csv("aapl.csv")

stream = EventStream()
for row in prices.itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.date,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)
```

:::{dropdown} I don't have such a file
Make one from the sample data: `make_prices().to_csv("aapl.csv")`.
:::

## From Yahoo Finance

[yfinance](https://ranaroussi.github.io/yfinance/) is a package that downloads free prices. Its columns start with a capital letter:

```py
import yfinance as yf

prices = yf.Ticker("AAPL").history(start="2020-01-01").tz_localize(None)

stream = EventStream()
for row in prices.itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.Open,
			high=row.High,
			low=row.Low,
			close=row.Close,
			volume=row.Volume,
		)
	)
```

`tz_localize(None)` removes the time zone, so that you can add events without one.

## Several stocks

Put all of them into the same stream. An outer loop goes through the stocks, and the inner one through the days:

```python
tables = {"AAPL": make_prices(1, days=2), "MSFT": make_prices(2, days=2)}

both = EventStream()
for symbol, table in tables.items():
	for row in table.itertuples():
		both.add(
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

for event in both:
	print(event.timestamp.date(), event.symbol)
```

```text
2022-01-03 AAPL
2022-01-03 MSFT
2022-01-04 AAPL
2022-01-04 MSFT
```

You added all of Apple first, and then all of Microsoft. The stream still gives you both stocks day by day.

## When your data is not perfect

| Your table | What to do |
|---|---|
| Has dates like `01/02/2024` | Say what they mean: `pd.to_datetime(table["date"], format="%d/%m/%Y")` |
| Has a column with a space, like `Adj Close` | Rename it: `table.rename(columns={"Adj Close": "adj_close"})` |
| Has the newest day first | Nothing, the stream sorts it |
| Has no volume | Use `volume=0`, and create the broker with `volume_limit=None` |
| Has more columns that you need | Pass them on: `extra={"forecast": row.forecast}`. [](../first-strategy/remembering-prices.md#your-own-signals) shows more |

A missing price is refused, because a bar without a close is no bar. Find such rows before you start:

```python
prices.loc[1, "close"] = None
print(prices[prices.isna().any(axis="columns")])
```

```text
         date   open   high    low  close   volume
1  2022-01-04  99.18  99.85  98.72    NaN  2353954
```

Then decide what to do. Look up the real price, or leave the row out with `prices.dropna()`. Don't fill in a guess: your strategy might trade on it.

## Are the prices adjusted?

Companies split their shares and pay dividends, and the price jumps on that day. Most sources change the older prices so that there's no jump. That's called **adjusted**, and then there is nothing for you to do. If yours aren't, you need to add `Split` and `Dividend` events. [](../markets/splits-and-dividends.md) helps you find out.

## Exercise

Load only the prices of 2023 from the table, and count the bars. A table with dates on the left lets you choose a year with `table.loc["2023"]`.

:::{dropdown} Solution
```python
one_year = EventStream()
for row in make_prices().loc["2023"].itertuples():
	one_year.add(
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

print(len(list(one_year)))
```

```text
260
```
:::

## What you learned

- Each row of a table becomes a bar, in a loop.
- pyquant's names are on the left, and the names of your columns on the right.
- Several stocks go into the same stream.

Next: [events that are not prices](your-own-events.md).
