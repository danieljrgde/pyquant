# Moving average crossover

**The idea:** the average price of the last 20 days reacts faster than that of the last 50. When the short average rises above the long one, prices have started to climb, so buy. When it falls below, sell.

It's the classic first strategy, because it needs only prices and has a clear rule for both directions.

```{literalinclude} ../../../examples/sma_crossover.py
:language: python
:start-at: "class SmaCrossover"
:end-before: "def main"
```

## How it works

- `recent_bars` returns 50 bars. The last 20 of them, `closes[-20:]`, give the short average.
- It waits while an order is open. Otherwise, it could buy twice before the first order fills.
- `cash * 0.98` leaves room for costs and for a higher price on the next morning.

## What happened

```python
from sample_data import make_prices
from sma_crossover import SmaCrossover

from pyquant import Backtest, Bar, Broker, EventStream, Stock

demo = Stock(symbol="DEMO")
stream = EventStream()
for row in make_prices().itertuples():
	stream.add(
		Bar(
			instrument=demo,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=45.55%, sharpe_ratio=0.86, max_drawdown=-29.63%, closed_trades=7)
```

```{eval-rst}
.. plot:: figures/results.py sma_crossover
   :alt: Above, the price with both averages and marks for each trade. Below, the growth of the strategy, which rises early and then stays flat.
```

One long rise in 2022 made nearly all the money. After that, the price moved sideways, and the strategy bought high and sold low several times. This is typical: following trends pays when there is one, and costs a little all the time in between.

## Things to try

- Other lengths: `SmaCrossover(short=10, long=100)`. Do neighboring values give similar results?
- Sell short instead of staying out, with `Broker(short_selling=True)`.
- Add a `stop_loss` to the purchase. Does it help, or does it just sell too early?
