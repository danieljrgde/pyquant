# Breakout with a bracket

**The idea:** a price that rises above its highest point of the last 20 days has broken out, and may keep rising. Buy it, and decide on both exits at once: take a profit of 10%, or accept a loss of 5%.

```{literalinclude} ../../../examples/breakout.py
:language: python
:start-at: "class Breakout"
:end-before: "def main"
```

## How it works

- `*earlier, today = ...` splits the bars into the 20 days before and the current one. Comparing today with itself would never give a new high.
- `take_profit` and `stop_loss` make the order a [bracket](../orders/brackets.md). The broker places both exits, and the strategy doesn't have to think about selling at all.
- The quantity follows from the **risk**. With 100,000 dollars, 1% is 1,000. If the stop-loss is 5 dollars below the price, 200 shares lose about 1,000 at worst.

## What happened

```python
from breakout import Breakout
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock

demo = Stock(symbol="DEMO")
stream = EventStream()
for row in make_prices(seed=3).itertuples():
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

results = Backtest(Breakout(), Broker(cash=100_000)).run(stream)
print(results)
print(f"{results.win_rate:.0%} of the trades won")
```

```text
BacktestResults(total_return=17.87%, sharpe_ratio=1.51, max_drawdown=-2.46%, closed_trades=18)
67% of the trades won
```

```{eval-rst}
.. plot:: figures/results.py breakout
   :alt: Above, a price that more than doubles, with marks for each trade. Below, the growth of the strategy, which reaches about 18 percent.
```

A gain is twice as large as a loss, so winning one trade in three would be enough to break even, before costs. This price rose for most of the time, which suits the strategy well.

The account grew far less than the stock, because each trade used only about 20% of the money. In return, the worst fall was tiny. To compare fairly, look at the Sharpe ratio instead of the return.

## Things to try

- Other exits: 15% and 5%, or a trailing stop instead of the take-profit.
- `Breakout(risk=0.03)`. What happens to the drawdown?
- `make_prices(seed=2)`, a price that falls in the end.
