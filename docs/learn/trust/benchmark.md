# Comparing with a benchmark

Your strategy made 24%. Is that good? If you had simply bought the stock and gone on holiday, you might have made 43%.

What you compare with is called a **benchmark**. It's usually something easy, such as holding the stock, or an index fund.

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

## Add one

Give `run` a series of prices, with dates as its index:

```python
from pyquant import Backtest, Broker
from sma_crossover import SmaCrossover

benchmark = prices["close"]
results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream, benchmark)

print(f"strategy: {results.total_return:.1%}")
print(f"holding:  {benchmark.iloc[-1] / benchmark.iloc[0] - 1:.1%}")
```

```text
strategy: 45.6%
holding:  42.6%
```

The chart for this comparison is `results.interactive_plots.cumulative_returns()`:

```{eval-rst}
.. live-chart:: cumulative_returns
```

Hover over the lines to compare them on any day. The benchmark in this chart is a second made-up stock.

## Was it skill, or the market?

If everything rises, your strategy probably rises too. Two numbers take the market out of it:

```python
print(f"beta:  {results.beta:.2f}")
print(f"alpha: {results.alpha:.1%}")
```

```text
beta:  0.54
alpha: 6.2%
```

- **{py:func}`beta <pyquant.performance.metrics.beta>`** is how much you move with the market. At 0.54, you gain or lose about half as much as it does.
- **{py:func}`alpha <pyquant.performance.metrics.alpha>`** is what's left per year after that. It's what you're looking for.

```{eval-rst}
.. plot:: figures/metric_figures.py beta
   :alt: Each dot is a day, with the return of the benchmark and that of the strategy. The slope of the line through them is beta.
```

A strategy with a beta of 1 and no alpha is just a complicated way to hold the market.

| Number | Good to know |
|---|---|
| {py:func}`correlation <pyquant.performance.metrics.correlation>` | How closely you follow the benchmark, from −1 to 1 |
| {py:func}`tracking_error <pyquant.performance.metrics.tracking_error>` | How far you stray from it in a year |
| {py:func}`information_ratio <pyquant.performance.metrics.information_ratio>` | What the straying brought you |

## Choose a fair one

| You trade | Compare with |
|---|---|
| One stock | Holding that stock |
| A list of stocks | Holding **the same** list in equal parts |
| The whole market | An index fund |
| Long and short, with little market risk | Cash in a savings account |

If you picked the stocks yourself, an index is not a fair comparison. You probably picked companies that you know, because they did well.

## Losing isn't always worse

A strategy that earns less than the benchmark can still be the better choice, if it falls less. Compare both with the same measure:

```python
from pyquant.performance import metrics

holding_fall = metrics.max_drawdown(benchmark)
print(f"worst fall, strategy: {results.max_drawdown:.1%}")
print(f"worst fall, holding:  {holding_fall:.1%}")
```

```text
worst fall, strategy: -29.6%
worst fall, holding:  -34.6%
```

## Exercise

Write a strategy that buys on the first day and holds. Compare it with the benchmark of the same stock. What beta and alpha do you expect?

:::{dropdown} Solution
```python
from pyquant import Strategy


class Hold(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)


results = Backtest(Hold(), Broker(cash=10_000)).run(stream, benchmark)
print(f"beta {results.beta:.2f}, alpha {results.alpha:.1%}")
```

```text
beta 0.98, alpha -0.2%
```

The beta is almost 1 and the alpha almost 0, because it *is* the benchmark. A little cash was left over.
:::

## What you learned

- A return means something only next to a benchmark.
- Beta is how much you move with the market, and alpha is what you add.
- Compare with something fair.

Next: [how backtests lie](common-traps.md).
