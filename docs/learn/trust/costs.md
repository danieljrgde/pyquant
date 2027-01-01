# Costs

Each time you buy or sell, you pay three times:

| Cost | What it is | In pyquant, unless you change it |
|---|---|---|
| **Commission** | What your broker charges | 0.1% of the value |
| **Spread** | You buy at the higher price and sell at the lower one | 0.05%, so half of it each way |
| **Slippage** | The price moves against you while you trade | 0.1% |

Together, that's a bit more than 0.2% for each purchase, and the same for each sale. It sounds like nothing.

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

## What they do over time

Here's a strategy that trades often. We run it four times: without costs, with the normal ones, and with two and four times as much:

```python
from pyquant import Backtest, Broker, FixedSlippage, FixedSpread, PercentageCommission, Strategy


class ShortTerm(Strategy):
	"""Holds the stock while its price is above its 5-day average."""

	def on_bar(self, bar: Bar) -> None:
		closes = [b.close for b in self.recent_bars(bar.symbol, 5)]
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > sum(closes) / len(closes) and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.97 // bar.close)
		elif bar.close < sum(closes) / len(closes) and held:
			self.sell(bar.instrument, held)


def open_account(times: float) -> Broker:
	"""An account with the usual costs, multiplied."""
	return Broker(
		cash=10_000,
		commission=PercentageCommission(0.001 * times),
		spread=FixedSpread(0.0005 * times),
		slippage=FixedSlippage(0.001 * times),
	)


for times in (0, 1, 2, 4):
	results = Backtest(ShortTerm(), open_account(times)).run(stream)
	trades = len(results.closed_trades)
	print(f"{times} x costs: {results.total_return:>6.1%} with {trades} trades")
```

```text
0 x costs:  14.5% with 103 trades
1 x costs: -26.8% with 103 trades
2 x costs: -53.3% with 103 trades
4 x costs: -80.7% with 103 trades
```

```{eval-rst}
.. plot:: figures/results.py cost_drag
   :alt: The growth of the same strategy with no costs, normal costs, and two and four times the costs. The lines spread apart, and the one with the highest costs ends lowest.
```

The idea is the same each time, and it makes money as long as trading is free. With the usual costs, the gain becomes a large loss. **The more often you trade, the more they decide.**

```{tip}
Test every strategy with double the costs. If it no longer works, it's too fragile for real life.
```

## Use your broker's prices

The defaults fit large stocks at an ordinary broker. Yours may be cheaper or more expensive:

```python
from pyquant import FixedCommission

# 1 dollar per order, and a stock that's traded a lot
cheap = Broker(cash=10_000, commission=FixedCommission(1.0), spread=FixedSpread(0.0002))

# A base fee plus a share of the value
both = Broker(cash=10_000, commission=[FixedCommission(1.0), PercentageCommission(0.0005)])

# No commission at all
free = Broker(cash=10_000, commission=[])
```

| What you trade | A realistic spread |
|---|---|
| Large stocks and funds | 0.01% to 0.05% |
| Smaller stocks | 0.1% to 1% |
| Large currency pairs | Below 0.01% |

A broker without commission isn't free. You still pay spread and slippage, and often a little more of them.

If your broker has special rules, such as a minimum fee, [write them yourself](../extending/costs.md).

## Who pays what

- **Market and stop orders** pay all three.
- **Limit orders** pay only the commission, because they wait for their price.

That doesn't make limits better in every case. They miss the trades that run away from them, and those are often the best ones.

[](../../concepts/fills/costs.md) works out the exact price of an order by hand.

## Exercise

How high can the costs get before `ShortTerm` stops making money? Try more steps between 0 and 4.

:::{dropdown} Solution
```python
for times in (0, 0.5, 1, 1.5, 2):
	results = Backtest(ShortTerm(), open_account(times)).run(stream)
	print(f"{times:>3} x costs: {results.total_return:>6.1%}")
```

```text
  0 x costs:  14.5%
0.5 x costs:  -8.5%
  1 x costs: -26.8%
1.5 x costs: -41.4%
  2 x costs: -53.3%
```
:::

## What you learned

- You pay commission, spread and slippage on every trade.
- They're on by default, and hurt most if you trade often.
- Test with your broker's costs, and then with twice as much.

Next: [is there enough to buy?](large-orders.md)
