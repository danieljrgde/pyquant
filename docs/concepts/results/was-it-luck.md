# Was it luck?

A Sharpe ratio of 0.86 over three years. Is that skill? You can't know for sure, but you can ask how often pure luck would do as well.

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

## How far from zero?

A strategy without any skill has a true Sharpe ratio of 0. But in a short test, it won't show exactly 0. Sometimes it looks good, and sometimes bad. The shorter the test, the more it jumps around.

{py:func}`sharpe_tstat <pyquant.performance.metrics.sharpe_tstat>` measures how far your result is from 0, compared to these jumps. Roughly:

$$
t \approx \text{Sharpe} \times \sqrt{\text{years}}
$$

```python
from pyquant import Backtest, Broker
from sma_crossover import SmaCrossover

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
years = len(results.daily_equity) / 252
print(
	f"{results.sharpe_ratio:.2f} over {years:.1f} years: about {results.sharpe_ratio * years**0.5:.2f}"
)
print(f"pyquant says: {results.sharpe_tstat:.2f}")
```

```text
0.86 over 3.0 years: about 1.48
pyquant says: 1.47
```

## The chance of luck

{py:func}`sharpe_pvalue <pyquant.performance.metrics.sharpe_pvalue>` turns this into a chance. It needs the `stats` extra:

```python
print(f"{results.sharpe_pvalue:.0%}")
```

```text
7%
```

Out of 100 strategies without any skill, about 7 would do this well over the same time. Below 5% is the usual limit for "probably not luck".

## How long do you have to test?

Turn the formula around. To reach a $t$ of 2, you need this many years:

| True Sharpe ratio | Years |
|---|---|
| 0.5 | 16 |
| 1.0 | 4 |
| 1.5 | 2 |
| 2.0 | 1 |

That's sobering. An honest strategy with a Sharpe ratio of 0.5 needs 16 years of data before you can tell it from luck.

## The catch

All this only holds if you tested **one** idea. Test 20 without any skill, and the chance that at least one gets below 5% is

$$
1 - 0.95^{20} = 64\%
$$

So be honest about how many versions you tried. [](../../learn/trust/common-traps.md) shows what 100 attempts with a coin look like.
