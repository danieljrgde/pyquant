# Plots

Pictures of a backtest. They need the `plots` extra, and [](../../getting-started/installation.md) shows how to add it.

| | Use them to |
|---|---|
| [Interactive plots](interactive.md) | Explore: zoom, move, and hover over a point to see its value |
| [Static plots](static.md) | Print, or put into a report: plain images |
| [Charts to change or save](charts.md) | Change a chart before you show it, or save it as a web page |

The first two are ready in the results:

```python
from sample_data import make_prices  # both are in the examples folder
from sma_crossover import SmaCrossover

from pyquant import Backtest, Bar, Broker, EventStream, Stock

aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in make_prices().itertuples():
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

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)

results.interactive_plots.dashboard()  # to explore
results.static_plots.dashboard()  # for a report
```

This is the interactive dashboard. Try it:

```{eval-rst}
.. live-chart:: dashboard
```

```{toctree}
:hidden:

interactive
static
charts
```
