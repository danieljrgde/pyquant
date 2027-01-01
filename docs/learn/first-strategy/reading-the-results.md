# Reading the results

A backtest gives you about 20 numbers. You need four of them to get a first impression, and the trades to understand it.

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

```python
from pyquant import Backtest, Broker
from sma_crossover import SmaCrossover

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
```

## Four questions

```python
print(f"How much did it make?     {results.total_return:.1%}")
print(f"How bad did it get?       {results.max_drawdown:.1%}")
print(f"Was it worth the risk?    {results.sharpe_ratio:.2f}")
print(f"How many trades was that? {len(results.closed_trades)}")
```

```text
How much did it make?     45.6%
How bad did it get?       -29.6%
Was it worth the risk?    0.86
How many trades was that? 7
```

**`total_return`** is the gain from start to end. 0.10 means 10%.

**`max_drawdown`** is the worst fall from a peak. Ask yourself honestly: would you have kept going after losing 30%? Most people stop exactly then.

```{eval-rst}
.. plot:: figures/results.py drawdown
   :alt: The equity of a strategy with a dashed line for its highest point so far. The area between them is the drawdown, and the deepest point is marked.
```

**`sharpe_ratio`** is the return compared to how much it jumped around. Both lines below end at the same point, but you'd sleep better with one of them:

```{eval-rst}
.. plot:: figures/metric_figures.py sharpe_ratio
   :alt: Two growing lines. One is steady and has a high Sharpe ratio, the other swings a lot and has a low one.
```

Around 0.5 is typical of stocks, and 1 is good. If it's above 2 over many years, look for a mistake.

**The number of trades** tells you how much to trust the rest. Seven trades can be luck. 200 are harder to explain that way.

## The trades

Numbers hide how they came about. `trades_table` has one row per trade:

```python
columns = ["quantity", "entry_price", "exit_price", "opened_at", "closed_at", "pnl"]
print(results.trades_table[columns].to_string(float_format="{:.2f}".format))
```

```text
   quantity  entry_price  exit_price  opened_at  closed_at      pnl
0     94.00       103.31      157.62 2022-03-30 2022-11-07  5080.97
1     91.00       161.43      170.52 2022-11-15 2023-03-28   796.53
2     84.00       185.29      168.08 2023-05-16 2023-06-15 -1475.47
3     94.00       149.32      130.06 2023-09-04 2023-09-29 -1836.63
4     86.00       143.10      166.04 2023-11-09 2024-02-21  1946.56
5     81.00       175.40      176.97 2024-03-26 2024-06-04    98.59
6    102.00       139.23      140.25 2024-10-16 2024-10-21    75.60
```

`pnl` means profit and loss. The first trade made more than all of them together. Without the rise of 2022, this strategy would have lost money. You can't see that in the total return.

It's a normal pandas table, so you can ask it anything:

```python
trades = results.trades_table
days = (trades["closed_at"] - trades["opened_at"]).dt.days
print(f"winners were held {days[trades['pnl'] > 0].mean():.0f} days on average")
print(f"losers were held  {days[trades['pnl'] <= 0].mean():.0f} days on average")
```

```text
winners were held 107 days on average
losers were held  28 days on average
```

`orders_table` shows all that you asked for, and `fills_table` all that you got.

## Pictures

```python
results.static_plots.dashboard()  # an image
results.interactive_plots.dashboard()  # zoom, and hover to see values
```

This is the interactive one:

```{eval-rst}
.. live-chart:: dashboard
```

[](../../reference/plots/index.md) shows each plot.

## More numbers

Once the first impression is good, go deeper. Each of these links to its formula and a picture:

| You want to know | Look at |
|---|---|
| The growth per year | {py:func}`cagr <pyquant.performance.metrics.cagr>` |
| How much it jumps around | {py:func}`volatility <pyquant.performance.metrics.volatility>` |
| The return per unit of bad days | {py:func}`sortino_ratio <pyquant.performance.metrics.sortino_ratio>` |
| The return per unit of the worst fall | {py:func}`calmar_ratio <pyquant.performance.metrics.calmar_ratio>` |
| How often a trade wins | {py:func}`win_rate <pyquant.performance.metrics.win_rate>` |
| How much is won for each dollar lost | {py:func}`profit_factor <pyquant.performance.metrics.profit_factor>` |
| The average profit of a trade | {py:func}`expectancy <pyquant.performance.metrics.expectancy>` |
| How likely it was luck | {py:func}`sharpe_pvalue <pyquant.performance.metrics.sharpe_pvalue>` |

A low win rate isn't bad by itself. Many good strategies lose often, but a little, and win rarely, but a lot.

## Was it good all the time?

A good average can hide a bad year. `rolling` calculates the same numbers for a moving window, here of 252 trading days, which is a year:

```python
last_year = results.rolling(252).sharpe_ratio.dropna()
print(f"best year:  {last_year.max():.2f}")
print(f"worst year: {last_year.min():.2f}")
```

```text
best year:  2.92
worst year: -1.35
```

## Exercise

How much did the three best trades earn together, and how much all others?

:::{dropdown} Solution
```python
profits = results.trades_table["pnl"].sort_values(ascending=False)
print(f"best three: {profits.head(3).sum():,.0f}")
print(f"the others: {profits.iloc[3:].sum():,.0f}")
```

```text
best three: 7,824
the others: -3,138
```
:::

## What you learned

- Return, worst fall, Sharpe ratio and the number of trades give a first impression.
- The trades show where the money came from.
- `rolling` shows whether it lasted.

That's the end of Part 2. So far, you buy at whatever the price is. In Part 3, you [choose your price](../orders/index.md).
