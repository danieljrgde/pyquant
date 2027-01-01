# Rebalancing

You put the same amount of money into three stocks. After a year, one has doubled. Now it makes up half of your money, and you depend on it more than you wanted. **Rebalancing** means to bring the amounts back to what you planned.

:::{dropdown} Load the prices of three stocks first
```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

tables = {"AAA": make_prices(1), "BBB": make_prices(3), "CCC": make_prices(5)}

stream = EventStream()
for symbol, table in tables.items():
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
```
:::

## Work out the changes

The recipe is always the same:

1. How much **should** I hold of each?
2. How much **do** I hold?
3. Trade the difference, and **sell first**.

```python
import pandas as pd

from pyquant import Backtest, Broker, Strategy, Timer

days = tables["AAA"].index
month_ends = days[days.month != (days + pd.offsets.BDay()).month]
stream.add(Timer(timestamp=day) for day in month_ends)


class EqualWeights(Strategy):
	def __init__(self, stocks: list[Stock]) -> None:
		self.stocks = stocks

	def on_timer(self, timer: Timer) -> None:
		value_each = self.portfolio.total_equity * 0.98 / len(self.stocks)
		changes = []
		for stock in self.stocks:
			wanted = value_each // self.market.prices[stock.symbol]
			changes.append((wanted - self.portfolio.quantity_held(stock.symbol), stock))

		for change, stock in sorted(changes, key=lambda pair: pair[0]):
			if change < 0:
				self.sell(stock, -change)
			elif change > 0:
				self.buy(stock, change)


stocks = [Stock(symbol=symbol) for symbol in tables]
results = Backtest(EqualWeights(stocks), Broker(cash=100_000)).run(stream)
print(results)
print(results.fills_table.groupby("symbol")["quantity"].count().to_dict())
```

```text
BacktestResults(total_return=34.54%, sharpe_ratio=0.85, max_drawdown=-27.75%, closed_trades=0)
{'AAA': 27, 'BBB': 32, 'CCC': 33}
```

Sorting by the change puts the negative ones first. Those are the sales.

Notice what rebalancing does: it sells a bit of what rose, and buys a bit of what fell.

## Skip small changes

Selling two shares to be exact costs more than it brings. Ignore changes below 1% of your money:

```python
class Relaxed(EqualWeights):
	def on_timer(self, timer: Timer) -> None:
		equity = self.portfolio.total_equity
		changes = []
		for stock in self.stocks:
			price = self.market.prices[stock.symbol]
			wanted = equity * 0.98 / len(self.stocks) // price
			change = wanted - self.portfolio.quantity_held(stock.symbol)
			if abs(change) * price > equity * 0.01:
				changes.append((change, stock))

		for change, stock in sorted(changes, key=lambda pair: pair[0]):
			if change < 0:
				self.sell(stock, -change)
			else:
				self.buy(stock, change)


relaxed = Backtest(Relaxed(stocks), Broker(cash=100_000)).run(stream)
for name, run in {"exact": results, "relaxed": relaxed}.items():
	fees = run.fills_table["commission"].sum()
	print(f"{name:<8}{len(run.fills):>3} fills, fees {fees:,.0f}, return {run.total_return:.1%}")
```

```text
exact    92 fills, fees 263, return 34.5%
relaxed  58 fills, fees 247, return 34.4%
```

A third fewer trades, and the same result. With a minimum fee per order, the relaxed version would clearly win.

## Other weights

`wanted` can come from any rule. Replace `1 / len(self.stocks)` by the weight of each stock:

| Weights | Effect |
|---|---|
| Equal | Simple, and hard to beat |
| By size of the company | Like an index fund |
| By calmness: `1 / volatility`, divided by the sum of all | Each stock adds about the same risk |
| By rank | More of the best |

## Speed

500 symbols over 500 days take one to two seconds. If it takes much longer, your own code is the likely reason, such as creating a pandas object for every bar. Plain lists are faster for small calculations.

## Exercise

Hold 60% in AAA and 40% in BBB, and nothing in CCC.

:::{dropdown} Solution
```python
class FixedWeights(Strategy):
	def __init__(self, weights: dict[str, float]) -> None:
		self.weights = weights

	def on_timer(self, timer: Timer) -> None:
		changes = []
		for symbol, weight in self.weights.items():
			value = self.portfolio.total_equity * 0.98 * weight
			wanted = value // self.market.prices[symbol]
			changes.append((wanted - self.portfolio.quantity_held(symbol), symbol))

		for change, symbol in sorted(changes):
			if change < 0:
				self.sell(Stock(symbol=symbol), -change)
			elif change > 0:
				self.buy(Stock(symbol=symbol), change)


strategy = FixedWeights({"AAA": 0.6, "BBB": 0.4})
results = Backtest(strategy, Broker(cash=100_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=19.81%, sharpe_ratio=0.46, max_drawdown=-32.61%, closed_trades=0)
```
:::

## What you learned

- Rebalancing trades the difference between what you want and what you have.
- Sort the changes, so that sales come first.
- Skip changes that cost more than they help.

That's the end of Part 5. Next, [more than plain stocks](../markets/index.md).
