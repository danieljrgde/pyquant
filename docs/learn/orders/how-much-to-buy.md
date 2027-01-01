# How much to buy

Two people have the same idea, and trade it at the same moments. One doubles the money, the other goes broke. The difference is how much they bought.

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

## Three ways to decide

**A fixed quantity.** Simple, but it ignores how much money you have:

```python
from pyquant import Backtest, Broker, Strategy


class FixedQuantity(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		self.buy(bar.instrument, 20, stop_loss=bar.close * 0.96)
```

**A share of your money.** It grows with your account, and shrinks with it too:

```python
class FixedShare(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		quantity = self.portfolio.total_equity * 0.50 // bar.close
		self.buy(bar.instrument, quantity, stop_loss=bar.close * 0.96)
```

**A fixed risk.** Decide what you may *lose*, and let the stop-loss set the quantity:

```python
class FixedRisk(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		stop_loss = bar.close * 0.96
		loss_per_share = bar.close - stop_loss
		quantity = self.portfolio.total_equity * 0.01 // loss_per_share
		self.buy(bar.instrument, quantity, stop_loss=stop_loss)


for strategy in (FixedQuantity(), FixedShare(), FixedRisk()):
	results = Backtest(strategy, Broker(cash=10_000)).run(stream)
	name = type(strategy).__name__
	print(f"{name:<14}{results.total_return:>6.1%}, worst fall {results.max_drawdown:.1%}")
```

```text
FixedQuantity   8.3%, worst fall -11.2%
FixedShare     21.1%, worst fall -23.0%
FixedRisk      10.8%, worst fall -13.9%
```

The three trade at similar moments. Only the amounts differ, and so do the results.

## Why risk is a good measure

Say your account has 10,000 dollars, and you accept to lose 1% on a trade. That's 100 dollars:

$$
\text{quantity} = \frac{\text{what you may lose}}{\text{price} - \text{stop-loss}} = \frac{100}{100 - 96} = 25
$$

With a stop-loss that is further away, you buy less:

| Price | Stop-loss | Loss per share | You buy | Worth | At worst, you lose about |
|---|---|---|---|---|---|
| 100 | 98 | 2 | 50 | 5,000 | 100 |
| 100 | 96 | 4 | 25 | 2,500 | 100 |
| 100 | 90 | 10 | 10 | 1,000 | 100 |

So a wild stock with a distant stop gets less money than a calm one. Each trade can hurt you equally.

## How much is too much?

Losses are harder to make up than they look:

| You lose | To get back, you need |
|---|---|
| 10% | 11% |
| 25% | 33% |
| 50% | 100% |
| 80% | 400% |

Many traders risk 1% per trade or less. Ten losses in a row, which do happen, then cost about 10%.

## Limits

- **You can't buy more than you can pay.** With a very close stop-loss, the formula gives a huge quantity. Take the smaller of the two: `min(quantity, self.portfolio.cash * 0.98 // bar.close)`.
- **A quantity of 0 is an error.** If your calculation may round down to 0, check it before you order.
- **A stop can be [jumped over](limit-and-stop.md#a-stop-is-no-promise).** Then you lose more than planned.
- **Fractions are allowed.** Leave out the rounding if your broker sells parts of a share.

## Exercise

How does the risk per trade change the result? Turn the 0.01 into a setting, and try 0.5%, 1%, 2% and 3%.

:::{dropdown} Solution
```python
class RiskSetting(Strategy):
	def __init__(self, risk: float) -> None:
		self.risk = risk

	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		stop_loss = bar.close * 0.96
		quantity = self.portfolio.total_equity * self.risk // (bar.close - stop_loss)
		quantity = min(quantity, self.portfolio.cash * 0.98 // bar.close)
		self.buy(bar.instrument, quantity, stop_loss=stop_loss)


for risk in (0.005, 0.01, 0.02, 0.03):
	results = Backtest(RiskSetting(risk), Broker(cash=10_000)).run(stream)
	print(f"{risk:.1%}: {results.total_return:>6.1%}, worst fall {results.max_drawdown:.1%}")
```

```text
0.5%:   5.4%, worst fall -7.7%
1.0%:  10.8%, worst fall -13.9%
2.0%:  21.1%, worst fall -23.0%
3.0%:  31.4%, worst fall -29.7%
```

The more you risk, the deeper the falls get.
:::

## What you learned

- The quantity matters as much as the idea.
- With a fixed risk, the distance to the stop-loss sets the quantity.
- Large losses need even larger gains to recover.

That's the end of Part 3. Your strategy can now do a lot. But [can you trust its result?](../trust/index.md)
