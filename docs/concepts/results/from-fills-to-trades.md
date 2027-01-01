# From fills to trades

A **trade** runs from the moment you open a position until you hold nothing of it anymore. It can have many fills.

:::{dropdown} A helper to write single days by hand
```python
from pyquant import Bar, Stock

aapl = Stock(symbol="AAPL")


def make_bar(
	day: str, open: float, high: float, low: float, close: float, volume: float = 1e6
) -> Bar:
	return Bar(
		instrument=aapl,
		timestamp=day,
		open=open,
		high=high,
		low=low,
		close=close,
		volume=volume,
	)
```
:::

## One trade, four fills

You buy twice, and sell twice:

```python
from pyquant import Backtest, Broker, FixedSlippage, FixedSpread, Strategy

prices = [100, 100, 120, 130, 130, 150, 150]
bars = [make_bar(f"2024-01-{2 + i:02}", p, p, p, p) for i, p in enumerate(prices)]


class Plan(Strategy):
	"""Trades these quantities, one per bar."""

	def __init__(self, *quantities: float) -> None:
		self.quantities = list(quantities)

	def on_bar(self, bar: Bar) -> None:
		quantity = self.quantities.pop(0) if self.quantities else 0
		if quantity > 0:
			self.buy(bar.instrument, quantity)
		elif quantity < 0:
			self.sell(bar.instrument, -quantity)


def run(strategy: Strategy, **settings: object) -> None:
	free = {"spread": FixedSpread(0), "slippage": FixedSlippage(0)}
	broker = Broker(cash=10_000, **free, **settings)
	results = Backtest(strategy, broker).run(bars)
	columns = ["quantity", "entry_price", "exit_price", "pnl"]
	print(results.trades_table[columns].round(2).to_string(index=False))


run(Plan(10, 10, 0, -5, -15))
```

```text
 quantity  entry_price  exit_price   pnl
     20.0        110.0       145.0 694.9
```

By hand:

| | Shares × price | Sum |
|---|---|---|
| Bought | 10 × 100 + 10 × 120 | 2,200, so 110 on average |
| Sold | 5 × 130 + 15 × 150 | 2,900, so 145 on average |
| Commission | 0.1% of 2,200 and of 2,900 | 5.10 |
| Profit | 2,900 − 2,200 − 5.10 | **694.90** |

## From long to short

If one order closes a position and opens the opposite one, a trade ends and another begins:

```python
run(Plan(10, 0, -20, 0, 10), short_selling=True, commission=[])
```

```text
 quantity  entry_price  exit_price    pnl
     10.0        100.0       130.0  300.0
    -10.0        130.0       150.0 -200.0
```

The second one has a negative quantity, because it was a short. It lost, because the price rose.

## What a trade doesn't contain

- **Dividends, interest and borrowing fees.** They belong to the account.
- **Positions that are still open.** They only count once they're closed. So a strategy that buys and holds has 0 closed trades, and its `win_rate` says nothing.

Both are in the equity. That's why the sum of all trades can differ from the total gain.

## The numbers about trades

| Metric | Calculated as |
|---|---|
| {py:func}`win_rate <pyquant.performance.metrics.win_rate>` | Trades with a profit / all trades |
| {py:func}`profit_factor <pyquant.performance.metrics.profit_factor>` | All profits / all losses |
| {py:func}`expectancy <pyquant.performance.metrics.expectancy>` | The average profit per trade |

Next: [the numbers about time](from-equity-to-sharpe.md).
