# Brackets

Before you buy, you should know two things: when you'd take your profit, and when you'd admit that you were wrong. With a **bracket**, you say both in the order itself:

```py
self.buy(aapl, 10, take_profit=110, stop_loss=95)
```

```{eval-rst}
.. plot:: figures/mechanics.py bracket
   :alt: A price is bought at 100. A take-profit waits at 110 and a stop-loss at 95. On day 9 the price reaches 110, the shares are sold and the stop-loss is cancelled.
```

The name comes from the two prices, which enclose the position like brackets in a text.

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

## One order becomes three

```python
from pyquant import Backtest, Broker, Strategy


class OneBracket(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50, take_profit=110, stop_loss=95)


results = Backtest(OneBracket(), Broker(cash=10_000)).run(stream)
columns = ["side", "type", "limit_price", "stop_price", "status", "status_reason"]
print(results.orders_table[columns].to_string(index=False, na_rep="-"))
```

```text
side   type  limit_price  stop_price    status           status_reason
 BUY market            -           -    FILLED                       -
SELL   stop            -        95.0    FILLED                       -
SELL  limit        110.0           - CANCELLED OCO: counterpart filled
```

You placed one order. Once it filled, the broker added the two exits: a limit for the profit, and a stop for the loss. The stop was reached first, so the broker cancelled the other one.

This is why brackets are useful. If you placed both exits yourself, you'd have to cancel one when the other fills. Forget it, and it may sell shares that you no longer have.

## Trade with brackets

The exits usually depend on the current price. And your strategy doesn't need a rule for selling anymore:

```python
class BuyStrength(Strategy):
	"""Buys after three rising days, with both exits set."""

	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		closes = [b.close for b in self.recent_bars(bar.symbol, 4)]
		if len(closes) == 4 and closes == sorted(closes):
			self.buy(
				bar.instrument,
				50,
				take_profit=bar.close * 1.06,
				stop_loss=bar.close * 0.97,
			)


results = Backtest(BuyStrength(), Broker(cash=10_000)).run(stream)
print(f"{len(results.closed_trades)} trades, {results.win_rate:.0%} won")
print(f"total: {results.total_return:.1%}")
```

```text
34 trades, 47% won
total: 14.4%
```

## How often do you need to win?

The two distances decide. If you win 6% or lose 3%, a win makes up for two losses:

$$
\text{share of wins you need} = \frac{\text{loss}}{\text{gain} + \text{loss}} = \frac{3}{6 + 3} = 33\%
$$

| Take-profit | Stop-loss | You need to win |
|---|---|---|
| 3% | 3% | 50% |
| 6% | 3% | 33% |
| 3% | 6% | 67% |

Costs come on top, so you need a little more than that.

## Good to know

- **You can leave one out.** With only `stop_loss`, the position stays open until you sell it or the stop does.
- **The prices have to make sense.** For a buy, the stop-loss is below the take-profit. Otherwise, you get an error.
- **For a short,** it's the other way round: `self.sell(aapl, 10, take_profit=90, stop_loss=105)`.
- **Selling earlier is up to you.** If you sell the position yourself, cancel the exits too: `for order in self.broker.open_orders(symbol): self.cancel(order)`.

If one bar reaches both exits, nobody can tell which came first. pyquant then assumes the stop-loss. [](../../concepts/orders/inside-a-bracket.md) explains this and other special cases.

## Exercise

Compare three versions of `BuyStrength`: one with both exits, one with only a take-profit, and one with only a stop-loss. What changes?

:::{dropdown} Solution
```python
class Variant(Strategy):
	def __init__(self, take_profit: float | None, stop_loss: float | None) -> None:
		self.take_profit = take_profit
		self.stop_loss = stop_loss

	def on_bar(self, bar: Bar) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		closes = [b.close for b in self.recent_bars(bar.symbol, 4)]
		if len(closes) == 4 and closes == sorted(closes):
			exits = {}
			if self.take_profit:
				exits["take_profit"] = bar.close * self.take_profit
			if self.stop_loss:
				exits["stop_loss"] = bar.close * self.stop_loss
			self.buy(bar.instrument, 50, **exits)


for name, variant in {
	"both": Variant(1.06, 0.97),
	"only take-profit": Variant(1.06, None),
	"only stop-loss": Variant(None, 0.97),
}.items():
	results = Backtest(variant, Broker(cash=10_000)).run(stream)
	trades = f"{len(results.closed_trades)} trades, {results.win_rate:.0%} won"
	print(f"{name:<17} {trades}, worst fall {results.max_drawdown:.0%}")
```

```text
both              34 trades, 47% won, worst fall -21%
only take-profit  9 trades, 100% won, worst fall -24%
only stop-loss    1 trades, 0% won, worst fall -23%
```

- **Only a take-profit:** every trade wins, because losers are never sold. But there are only 9 trades. The strategy spent most of its time waiting for a loss to go away.
- **Only a stop-loss:** it lost once. Then the price rose, and nothing ever told it to take the profit.
:::

## What you learned

- `take_profit` and `stop_loss` add both exits to an order.
- When one fills, the broker cancels the other.
- The distances tell you how often you need to win.

Next: [how long an order waits](waiting-and-cancelling.md).
