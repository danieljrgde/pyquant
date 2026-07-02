# pyquant

Event-driven backtesting framework for quantitative equity strategies, built from scratch in Python.

The core design is a plugin architecture: every component (fill simulation, spread model, slippage, commissions, strategy) is an interchangeable ABC. Swap any piece without touching the engine.

## Features

- **Data types:** OHLCV bars, tick data, level-2 order book snapshots
- **Order types:** Market, limit, stop, stop-limit, trailing stop, bracket/OCO
- **Time-in-force:** GTC, DAY, IOC, FOK, GTD
- **Fill simulation:** Configurable spread, slippage, and commission models
- **Portfolio:** Multi-currency, leverage, corporate actions (splits, dividends), session-aware execution
- **Analytics:** Sharpe, Sortino, Calmar, Jensen's α, β, information ratio, tracking error, rolling metrics, statistical significance (t-stat, p-value)
- **Visualization:** Interactive Altair dashboards and static Matplotlib plots

## Installation

```bash
pip install pyquant              # core only
pip install pyquant[plots]       # adds matplotlib and altair
pip install pyquant[stats]       # adds scipy for p-value functions
pip install pyquant[plots,stats] # everything
```

## Quick start

```python
import pandas as pd
from pyquant import (
    Backtest, Broker, Portfolio, Strategy,
    OHLCVFillPolicy, FixedSpread, FixedSlippage, PercentageCommission,
    Stock, Currency, MarketOrder, OrderSide, OHLCV,
)
from pyquant.event.event import MarketEvent
from pandas import Timestamp


class BuyAndHold(Strategy):
    """Buys the full position on the first bar and holds."""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self._invested = False

    def on_timestamp(self, ts, prices, portfolio, broker, sessions) -> list:
        if self._invested or self.symbol not in prices:
            return []
        event = prices[self.symbol]
        qty = int(portfolio.cash // event.last_price)
        self._invested = True
        return [MarketOrder(
            instrument=event.instrument,
            side=OrderSide.BUY,
            quantity=float(qty),
            timestamp=ts,
        )]


# Build event stream from your data source
aapl = Stock(symbol="AAPL", currency=Currency.USD)
events = [
    OHLCV(instrument=aapl, timestamp=Timestamp("2024-01-02"),
          open=185.0, high=188.0, low=183.0, close=187.0, volume=55_000_000),
    # ... more bars
]

portfolio = Portfolio(balances={Currency.USD: 100_000.0})
broker = Broker(
    fill_policy=OHLCVFillPolicy(
        spread=FixedSpread(spread_pct=0.0005),
        slippage=FixedSlippage(slippage_pct=0.001),
    ),
    commissions=[PercentageCommission(buy_pct=0.001, sell_pct=0.001)],
    portfolio=portfolio,
)

results = Backtest(BuyAndHold("AAPL"), portfolio, broker).run(iter(events))

print(results)
# BacktestResults(total_return=+12.34%, sharpe=1.21, max_dd=-8.76%, trades=1)

print(results.summary())
results.iplot.dashboard()   # interactive Altair dashboard
results.plot.dashboard()    # static Matplotlib dashboard
```

## Examples

[`examples/sma_crossover.ipynb`](examples/sma_crossover.ipynb): SMA crossover strategy on real AAPL data (2022–2025) fetched from Yahoo Finance. Walks through broker setup, strategy logic, and the full results tearsheet with interactive Altair charts.

```bash
uv sync --group examples
uv run jupyter lab examples/sma_crossover.ipynb
```

[`examples/momentum.py`](examples/momentum.py): MA crossover strategy on synthetic OHLCV data. Runs end-to-end with no external data dependencies and prints a full performance summary.

```bash
uv run python examples/momentum.py
```

## Analytics

`BacktestResults` exposes the full performance tearsheet as Python attributes:

| Category | Metrics |
|---|---|
| Return | `total_return`, `cagr()`, `volatility()` |
| Risk-adjusted | `sharpe_ratio()`, `sortino_ratio()`, `calmar_ratio()` |
| Drawdown | `max_drawdown`, `rolling_drawdown()` |
| Benchmark | `alpha()`, `beta()`, `information_ratio()`, `tracking_error()`, `correlation()` |
| Rolling | `rolling_sharpe()`, `rolling_volatility()`, `rolling_beta()` |
| Statistical | `sharpe_tstat()`, `sharpe_pvalue()`, `returns_tstat()`, `returns_pvalue()` |
| Trades | `win_rate`, `profit_factor`, `expectancy`, `closed_trades` |

Pass a benchmark series to `Backtest.run(stream, benchmark=...)` to unlock the benchmark and benchmark-relative metrics.

## Architecture

| Component | ABC | Built-in implementations |
|---|---|---|
| Fill simulation | `FillPolicy` | `OHLCVFillPolicy`, `TickFillPolicy`, `OrderBookFillPolicy`, `CompositeFillPolicy` |
| Spread model | `Spread` | `FixedSpread`, `QuotedSpread`, `TopOfBookSpread` |
| Slippage model | `Slippage` | `FixedSlippage`, `VolumeSlippage` |
| Commission model | `Commission` | `FixedCommission`, `PercentageCommission` |
| Strategy | `Strategy` | (implement directly) |
| Instrument | `Instrument` | `Stock`, `ETF`, `SpotCrypto`, `ForexPair`, `Future`, `Option` |

Subclass any ABC to extend without modifying the engine.

## Development

```bash
uv sync --all-groups          # install with dev dependencies
uv run pytest                 # run tests
uv run ruff check --fix       # lint
uv run ruff format            # format
pre-commit install            # install git hooks
```
