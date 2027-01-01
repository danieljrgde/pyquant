# Commissions and costs

[Part 4](../trust/costs.md) showed the costs that come with pyquant. Real price lists are often stranger. Here you write them down yourself.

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

To see the effect, this helper buys once and shows the first fill:

```python
from pyquant import Backtest, Broker, Strategy


class BuyOnce(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)


def show_first_fill(broker: Broker) -> None:
	fill = Backtest(BuyOnce(), broker).run(stream).fills[0]
	print(f"{fill.quantity:g} at {fill.price:.3f}, commission {fill.commission:.2f}")


show_first_fill(Broker(cash=10_000))
```

```text
50 at 99.304, commission 4.97
```

## Your broker's commission

This broker charges half a cent per share, but at least 1 dollar. Write a subclass of {py:class}`~pyquant.Commission` with one method:

```python
from pyquant import Commission, Order


class PerShare(Commission):
	def __init__(self, per_share: float = 0.005, minimum: float = 1.0) -> None:
		self.per_share = per_share
		self.minimum = minimum

	def calculate(self, order: Order, execution_price: float) -> float:
		return max(order.quantity * self.per_share, self.minimum)


show_first_fill(Broker(cash=10_000, commission=PerShare()))
```

```text
50 at 99.304, commission 1.00
```

Return the fee for the **whole** order. If an order fills in parts, pyquant works out what each part adds, so the minimum is charged only once.

## Your own spread

When prices are wild, the distance between buyers and sellers grows. `get_bid_ask` returns both prices:

```python
from pyquant import Spread, Trade


class NervousSpread(Spread):
	"""Wider on days on which the price moved a lot."""

	def get_bid_ask(self, event: Bar | Trade) -> tuple[float, float]:
		price = event.last_price
		half = price * 0.0002
		if isinstance(event, Bar):
			half += (event.high - event.low) * 0.02
		return price - half, price + half


show_first_fill(Broker(cash=10_000, spread=NervousSpread()))
```

```text
50 at 99.322, commission 4.97
```

`event.last_price` is the price at which the order would fill without any costs.

## Your own slippage

Here, selling is worse than buying, because people sell in a panic:

```python
from pyquant import OrderSide, Slippage


class PanicSlippage(Slippage):
	def apply(self, order: Order, bid: float, ask: float, event: Bar | Trade) -> float:
		if order.side == OrderSide.BUY:
			return ask * 1.001
		return bid * 0.998


show_first_fill(Broker(cash=10_000, slippage=PanicSlippage()))
```

```text
50 at 99.304, commission 4.97
```

`order.quantity` is only what fills now. So large orders that fill in parts are treated correctly.

## Test it by hand

Try your class on its own, with numbers that you can check in your head. 1,000 shares × 0.005 are 5 dollars, and 10 shares cost the minimum:

```python
for quantity in (1_000, 10):
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=quantity)
	print(PerShare().calculate(order, execution_price=100))
```

```text
5.0
1.0
```

## Exercise

Write a commission with two steps: 0.1% of the value up to 10,000 dollars, and 0.05% of everything above that.

:::{dropdown} Solution
```python
class TwoSteps(Commission):
	def calculate(self, order: Order, execution_price: float) -> float:
		value = order.quantity * execution_price
		return min(value, 10_000) * 0.001 + max(value - 10_000, 0) * 0.0005


order = Order(instrument=aapl, side=OrderSide.BUY, quantity=300)
print(f"{TwoSteps().calculate(order, execution_price=100):.2f}")
```

```text
20.00
```

10 dollars for the first 10,000, and 10 for the other 20,000.
:::

## What you learned

- `Commission`, `Spread` and `Slippage` each need one method.
- A commission is always for the whole order.
- Test your class alone first.

Next: [change how orders fill](fill-rules.md).
