# pyquant

Test trading strategies on past prices, before you risk money on them.

**[Read the documentation](https://danieljrgde.github.io/pyquant/)**

pyquant replays the past one event at a time. Your strategy sees each price as it arrives, sends orders to a simulated broker, and finds out how much it would have made. It's built like real trading: you have an account at a broker, an exchange fills your orders, and your portfolio holds what you own.

## Features

- **Data:** bars, single trades, quotes (level 1) and order books (level 2)
- **Orders:** market, limit, stop, stop-limit, trailing stop and brackets, with all common times in force
- **Realistic fills:** commission, spread, slippage, and large orders that fill in parts
- **Account:** several currencies, leverage, short selling, margin calls, splits, dividends, and futures and options that expire
- **Results:** return, risk, comparison with a benchmark, statistical significance, and interactive plots
- **Open for changes:** replace the commission, slippage, fill rules or instruments with your own

## Installation

pyquant needs Python 3.15 or newer:

```bash
# with extras: plots (matplotlib, altair) and stats (scipy, for p-values)
pip install "pyquant[plots,stats] @ git+https://github.com/danieljrgde/pyquant"
```

Install it from GitHub, because the `pyquant` package on PyPI is an unrelated project.

## Quick start

```python
import pandas as pd

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class AboveAverage(Strategy):
	"""Holds a stock while its price is above its 50-day average."""

	def on_bar(self, bar: Bar) -> None:
		closes = [recent.close for recent in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return
		average = sum(closes) / 50
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)


# One row per day, with the columns date, open, high, low, close and volume
aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in pd.read_csv("aapl.csv").itertuples():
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

results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream)

print(results)
results.interactive_plots.dashboard()
```

```text
BacktestResults(total_return=24.25%, sharpe_ratio=0.52, max_drawdown=-27.52%, closed_trades=26)
```

You have no prices at hand? The [examples](examples) run without any:

```bash
uv run python examples/sma_crossover.py
```

## Documentation

| Start here | To |
|---|---|
| [Your first backtest](docs/getting-started/first-backtest.md) | Go from a table of prices to a strategy you can judge |
| [Trading in ten minutes](docs/getting-started/trading-basics.md) | Learn what orders, spreads, shorts and margin are |
| [The course](docs/learn/index.md) | Learn everything step by step, starting with a single event |
| [The big picture](docs/concepts/big-picture.md) | See the parts of pyquant and how they relate |
| [Common traps](docs/learn/trust/common-traps.md) | Avoid the traps of backtesting |

The [website](https://danieljrgde.github.io/pyquant/) has all of it, with figures, search and the full reference. To build it yourself and open `build/docs/index.html`:

```bash
uv sync --all-groups --all-extras
uv run sphinx-build docs build/docs
```

## Development

```bash
uv run ruff check --fix  # lint
uv run ruff format       # format
uv run ty check          # type check
uv run pytest            # test, including every example in the docs
```

[Development](docs/development.md) has the details.

## License

[MIT](LICENSE)
