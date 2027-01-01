# Running a backtest

You have used this line a few times now:

```py
results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream)
```

It brings four things together. Let's take it apart.

```{mermaid}
flowchart LR
    stream[["stream<br/><i>what happened</i>"]] --> backtest
    strategy["Strategy<br/><i>your plan</i>"] --> backtest
    broker["Broker<br/><i>your account</i>"] --> backtest
    backtest["Backtest<br/><i>replays the past</i>"] --> results["results<br/><i>how it went</i>"]
```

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

## Step by step

```python
from pyquant import Backtest, Broker
from sma_crossover import SmaCrossover  # from the examples folder

strategy = SmaCrossover()
broker = Broker(cash=10_000)
backtest = Backtest(strategy, broker)

results = backtest.run(stream)
print(results)
```

```text
BacktestResults(total_return=45.55%, sharpe_ratio=0.86, max_drawdown=-29.63%, closed_trades=7)
```

This strategy is like yours from the last chapter, but compares two averages. Save [sma_crossover.py](https://github.com/danieljrgde/pyquant/blob/main/examples/sma_crossover.py) next to your script, or use your own strategy instead.

## The broker is your account

A {py:class}`~pyquant.Broker` holds your money and carries out your orders. Only `cash` is required. The other settings already have sensible values:

| Setting | Without it | You'll meet it in |
|---|---|---|
| `commission`, `spread`, `slippage` | Trading costs about 0.2% | [](../trust/costs.md) |
| `volume_limit` | You get at most 10% of the volume | [](../trust/large-orders.md) |
| `short_selling` | You can only sell what you have | [](../markets/short-selling.md) |
| `leverage` | You can only spend what you have | [](../markets/margin.md) |

Because you created the broker, you can still look into it after the run:

```python
print(f"cash at the end: {broker.portfolio.cash:,.2f}")
print(f"orders placed:   {len(broker.orders)}")
```

```text
cash at the end: 418.10
orders placed:   15
```

## Each run needs a new account

After a run, the account isn't empty anymore. If you used it again, the second run would start with the money and shares of the first. So pyquant refuses:

```python
try:
	Backtest(SmaCrossover(), broker).run(stream)
except ValueError as error:
	print(error)
```

```text
This broker was already used, so its account isn't at the start anymore. Create a new Broker for each run.
```

Create the strategy anew as well. pyquant can't know which of your own notes, such as `days_held`, have to be reset. The stream is different: you can use it as often as you like.

## Try several settings

With a new strategy and a new broker for each run, a loop can compare settings:

```python
import pandas as pd

runs = {}
for short in (10, 20, 30):
	run = Backtest(SmaCrossover(short=short), Broker(cash=10_000)).run(stream)
	runs[f"{short} days"] = run.summary()

table = pd.DataFrame(runs).T
print(table[["total_return", "sharpe_ratio", "max_drawdown", "closed_trades"]].round(2))
```

```text
         total_return  sharpe_ratio  max_drawdown  closed_trades
10 days          0.37          0.73         -0.23            9.0
20 days          0.46          0.86         -0.30            7.0
30 days          0.35          0.69         -0.32            6.0
```

`summary()` returns the main numbers as a dictionary, so several runs fit into one table.

Look at the neighbors, and not only at the best row. If 20 days were great and 10 and 30 terrible, it would probably be luck. [](../trust/common-traps.md) shows how easily that happens.

## Settings of the run

`run` has a few options that change how the results are calculated:

| Option | Meaning |
|---|---|
| `benchmark` | Prices to [compare with](../trust/benchmark.md) |
| `periods_per_year` | Trading days in a year: 252 for stocks, 365 for crypto, and 52 for weekly bars |
| `risk_free_rate` | What you'd earn without risk, such as 0.03 in a savings account |

## Exercise

How much does the starting money matter? Run the strategy with 500, 10,000 and 1,000,000 dollars, and compare the total return.

:::{dropdown} Solution
```python
for cash in (500, 10_000, 1_000_000):
	run = Backtest(SmaCrossover(), Broker(cash=cash)).run(stream)
	print(f"{cash:>9,}: {run.total_return:.1%}")
```

```text
      500: 38.9%
   10,000: 45.6%
1,000,000: 45.9%
```

With 500 dollars, you can buy only a few whole shares, and a lot of cash is left over.
:::

## What you learned

- A backtest needs a strategy, a broker and a stream.
- The broker and the strategy are used up by a run. The stream isn't.
- `summary()` makes it easy to compare runs.

Next: [what all these numbers mean](reading-the-results.md).
