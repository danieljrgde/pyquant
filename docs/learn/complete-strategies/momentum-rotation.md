# Momentum rotation

**The idea:** stocks that rose the most in recent months often keep doing better for a while. Every month, rank all stocks by their return, and hold the best two.

```{literalinclude} ../../../examples/momentum_rotation.py
:language: python
:start-at: "class MomentumRotation"
:end-before: "def main"
```

## How it works

- A `Timer` at the end of each month calls `on_timer`, once the bars of all stocks are in. In `on_bar`, some prices would still be from yesterday. See [](../several-symbols/timers.md).
- `returns` compares each stock's last price with the one 120 days ago. `best` holds the symbols with the highest.
- `changes` is what has to be bought (positive) or sold (negative) for each stock. Sorted from low to high, **sells come first**, and their money pays for the buys.

## What happened

```python
import pandas as pd
from momentum_rotation import MomentumRotation
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Timer

prices = {f"STOCK{seed}": make_prices(seed) for seed in range(1, 7)}
days = prices["STOCK1"].index
month_ends = days[days.month != (days + pd.offsets.BDay()).month]

stream = EventStream()
for symbol, table in prices.items():
	for row in table.itertuples():
		stream.add(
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
stream.add(Timer(timestamp=day) for day in month_ends)

results = Backtest(MomentumRotation([*prices]), Broker(cash=100_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=5.02%, sharpe_ratio=0.19, max_drawdown=-23.48%, closed_trades=11)
```

```{eval-rst}
.. plot:: figures/results.py momentum_rotation
   :alt: The growth of the strategy compared with holding all six stocks. The strategy stays below and ends near 5 percent, the six stocks near 28 percent.
```

It lost to simply holding all six. That's no surprise: these prices are made up independently of each other, so past winners have no reason to keep winning. The strategy found patterns in noise and paid costs for it.

This is a useful test for any idea. If a strategy does well on random prices, something is wrong with the test.

## Things to try

- Your own stocks. Is there momentum in real prices?
- `hold=3`, or `days=60`.
- Skip changes that are worth less than 1% of the equity. How much does that save?
- Weight the stocks by their volatility, so that each adds the same risk.
