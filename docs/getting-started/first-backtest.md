# Your first backtest

In this tutorial, you test a simple idea: **hold a stock while its price is above its average of the last 50 days, and stay out otherwise**. At the end, you know whether it beats doing nothing, and how you found out.

You need no knowledge of finance. If a word is new, look it up in the [glossary](../glossary.md) or read [](trading-basics.md) first.

## 1. Load the prices

pyquant needs one row per day, with the open, high, low and close price and the volume. This is a {term}`bar`. Here they come from a CSV file:

```python
import pandas as pd

prices = pd.read_csv("aapl.csv")
print(prices.head(3))
```

```text
         date   open    high    low   close   volume
0  2022-01-03  99.02   99.41  98.68   99.13  4542109
1  2022-01-04  99.18   99.85  98.72   98.93  2353954
2  2022-01-05  99.00  101.45  98.72  101.31  4936412
```

:::{dropdown} I don't have such a file
Make one with the [sample data](installation.md#data-for-the-examples). All results on this page come from it:

```python
from sample_data import make_prices

make_prices().to_csv("aapl.csv")
```

The prices are made up. The results say nothing about the real Apple stock.
:::

Then create a bar for each row, and add it to an {py:class}`~pyquant.EventStream`. That's the list of everything that happens in your backtest, in time order:

```python
from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")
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

first, *_, last = stream
print("from", first.timestamp.date(), "to", last.timestamp.date())
```

```text
from 2022-01-03 to 2024-11-15
```

On the left are the names pyquant uses, and on the right the columns of your table. If yours are called differently, change only the right side.

If a price is missing or a date appears twice, you get an error. A backtest on broken data is worse than none.

## 2. Write the strategy

A strategy is a class. pyquant calls its `on_bar` method for every bar, in order:

```python
from pyquant import Bar, Strategy


class AboveAverage(Strategy):
	"""Holds a stock while its price is above its 50-day average."""

	def on_bar(self, bar: Bar) -> None:
		closes = [recent.close for recent in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return  # not enough prices for an average yet

		average = sum(closes) / 50
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)
```

Going through it line by line:

- `self.recent_bars(symbol, 50)` returns the last 50 bars, with the current one at the end. In the first weeks there are fewer, so the strategy waits.
- `self.portfolio` is what you own. `quantity_held` is 0 if you hold nothing.
- `self.buy(...)` sends an order to the broker. `//` rounds down to whole shares.
- The strategy spends only 98% of its cash. The order fills at the **next** day's open, which can be a little higher, and there are costs. An order you can't pay is rejected.

That "next day" is important. When you know today's closing price, the market has closed, so you can't trade at it anymore. pyquant never lets an order fill on the bar that caused it.

## 3. Run it

Open an account with 10,000 dollars and replay the past:

```python
from pyquant import Backtest, Broker

results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=24.25%, sharpe_ratio=0.52, max_drawdown=-27.52%, closed_trades=26)
```

## 4. Read the results

`summary()` lists the most important numbers:

```python
for name, value in results.summary().items():
	if name != "elapsed_seconds":
		print(f"{name:<16}{value:>10.3f}")
```

```text
total_return         0.242
cagr                 0.076
volatility           0.167
sharpe_ratio         0.520
sortino_ratio        0.763
max_drawdown        -0.275
calmar_ratio         0.275
realized_pnl      2537.217
win_rate             0.269
profit_factor        1.423
expectancy          97.585
closed_trades       26.000
```

What they say:

- **`total_return`**: the account grew by 24% in almost three years.
- **`max_drawdown`**: at its worst, it was 28% below its earlier peak. Would you have kept going?
- **`sharpe_ratio`**: the return compared to how much it jumped around. Below 0.5 is weak, and above 1 is good.
- **`win_rate`**: only about one trade in four made money. That's normal for a strategy that follows trends: many small losses, and a few large gains.

Look at single trades to see this:

```python
trades = results.trades_table[["opened_at", "closed_at", "entry_price", "exit_price", "pnl"]]
best = trades.sort_values("pnl", ascending=False).head(4)
print(best.to_string(index=False, float_format="{:.2f}".format))
```

```text
 opened_at  closed_at  entry_price  exit_price     pnl
2022-05-16 2022-10-21       105.30      151.66 4287.47
2023-10-30 2024-02-06       140.22      161.90 2052.50
2022-12-08 2023-03-15       158.64      180.92 1887.35
2022-03-24 2022-05-11       100.55      103.24  234.20
```

The three best trades earned about 8,200 dollars, more than three times the profit of all trades together. The rest lost money overall.

## 5. Compare it with doing nothing

A gain means little by itself. What if you had simply bought the stock and kept it? That is your {term}`benchmark`:

```python
benchmark = prices.set_index(pd.to_datetime(prices["date"]))["close"]
results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream, benchmark)

print(f"Strategy: {results.total_return:.0%}")
print(f"Holding:  {benchmark.iloc[-1] / benchmark.iloc[0] - 1:.0%}")
```

```text
Strategy: 24%
Holding:  43%
```

```{eval-rst}
.. plot:: figures/results.py first_backtest
   :alt: Above, the price with its 50-day average and marks where the strategy traded. Below, the growth of the strategy compared with holding the stock.
```

**The strategy lost to doing nothing.** It stayed out during part of the falls, but it often came back late, and it paid costs every time. Most simple strategies end like this. Finding out here cost you a minute instead of your savings.

## 6. See what costs do

How much of the difference is due to costs? Run it again in a world without any:

```python
from pyquant import FixedSlippage, FixedSpread

free = Broker(cash=10_000, commission=[], spread=FixedSpread(0), slippage=FixedSlippage(0))
without_costs = Backtest(AboveAverage(), free).run(stream)

print(f"With costs:    {results.total_return:.0%}")
print(f"Without costs: {without_costs.total_return:.0%}")
```

```text
With costs:    24%
Without costs: 40%
```

Costs explain most of the gap. The strategy went in and out 26 times, and each time it paid commission, half the {term}`spread` and {term}`slippage`. This is why pyquant switches costs on by default.

```{tip}
Create a new `Broker` for each run. A broker remembers its account, so pyquant refuses to use one twice.
```

## What you learned

1. You create a `Bar` for each row of your prices, and add it to an `EventStream`.
2. A `Strategy` decides in `on_bar`, and trades with `buy` and `sell`.
3. A `Backtest` replays the stream with a `Broker`, and returns the results.
4. Orders fill on the next bar, and cost money.
5. A result only means something next to a benchmark.

## Where to go next

- [](../concepts/big-picture.md) explains the parts you just used.
- [](../learn/orders/index.md) shows better ways to buy and sell than at the market price.
- [](../learn/complete-strategies/index.md) has complete strategies to change and play with.
- [](../learn/trust/common-traps.md) explains the traps of backtesting. Read it before you believe a good result.
