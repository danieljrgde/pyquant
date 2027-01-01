# Inside a bracket

A bracket is an order that brings its own exits. You place one order, and the broker manages three:

```{mermaid}
sequenceDiagram
    participant Strategy
    participant Broker
    participant Exchange

    Strategy->>Broker: buy 10, take_profit=110, stop_loss=95
    Broker->>Exchange: buy 10
    Exchange-->>Broker: filled at 100
    Broker->>Exchange: sell 10 at 110 or better (take-profit)
    Broker->>Exchange: sell 10 once it falls to 95 (stop-loss)
    Note over Exchange: a week later, the price reaches 110
    Exchange-->>Broker: take-profit filled
    Broker->>Exchange: cancel the stop-loss
    Broker-->>Strategy: on_fill, on_order_update
```

The exits only exist once you hold something. Before that, there would be nothing to sell.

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

This helper places one bracket, and shows all orders that come from it:

```python
from pyquant import Backtest, Broker, Strategy


class OneBracket(Strategy):
	def __init__(self, quantity: float, limit_price: float | None) -> None:
		self.quantity = quantity
		self.limit_price = limit_price

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(
				bar.instrument,
				self.quantity,
				limit_price=self.limit_price,
				take_profit=110,
				stop_loss=95,
			)


def show_orders(bars: list[Bar], quantity: float = 10, limit_price: float | None = None) -> None:
	results = Backtest(OneBracket(quantity, limit_price), Broker(cash=10_000)).run(bars)
	for order in results.orders:
		name = f"{order.side.value} {order.order_type.value}"
		filled = f"{order.filled_quantity:g} of {order.quantity:g}"
		print(f"{name:<12}{order.status.value:<10}{filled:<10}{order.status_reason or ''}")
```

## Both exits in one bar

This bar goes from 94 to 111, so it reaches both exits. Which came first? The bar doesn't say:

```python
show_orders(
	[
		make_bar("2024-01-02", 100, 101, 99, 100),
		make_bar("2024-01-03", 100, 101, 99, 100),
		make_bar("2024-01-04", 100, 111, 94, 105),
	]
)
```

```text
BUY market  FILLED    10 of 10  
SELL stop   FILLED    10 of 10  
SELL limit  CANCELLED 0 of 10   OCO: counterpart filled
```

pyquant assumes the **stop-loss**. If a backtest has to guess, it should guess against you. If this happens often with your data, your exits are too close together for your bars. Use shorter bars.

## The entry fills in parts

With little [volume](../fills/partial-fills.md), the entry takes several days. The exits always match what you hold so far, so you're protected from the first share on. Here you want 50 at 100 or less, and there are only 10 per day:

```python
show_orders(
	[
		make_bar("2024-01-02", 100, 101, 99, 100, volume=100),
		make_bar("2024-01-03", 100, 101, 99, 100, volume=100),
		make_bar("2024-01-04", 100, 101, 99, 100, volume=100),
		make_bar("2024-01-05", 102, 111, 101, 110, volume=1_000),
	],
	quantity=50,
	limit_price=100,
)
```

```text
BUY limit   CANCELLED 20 of 50  bracket exit filled
SELL stop   CANCELLED 0 of 20   OCO: counterpart filled
SELL limit  FILLED    20 of 20  
```

After two days, you had 20 shares. On 5 January, the price rose to the take-profit. So the broker sold the 20, and cancelled the rest of the purchase. Otherwise, you could get another 30 later, although the trade is over.

## On the day of the purchase

Can an exit fill on the same bar as the entry? It depends on whether the bar tells what came after:

| The entry was | It filled | On the same bar |
|---|---|---|
| A market order | At the open, so the whole day came after it | Both exits can fill |
| A limit or stop order | Somewhere in the middle | Only the stop-loss can fill |

In the second case, the high of the day may have been before you bought. So counting a profit from it would be too kind.

## If you close it yourself

The broker doesn't cancel the exits when you sell with an order of your own. Cancel them first:

```python
class CloseEarly(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10, take_profit=110, stop_loss=95)
		elif self.portfolio.quantity_held(bar.symbol):
			for order in self.broker.open_orders(bar.symbol):
				self.cancel(order)
			self.sell(bar.instrument, self.portfolio.quantity_held(bar.symbol))
```

Next: [at which price do orders fill?](../fills/index.md)
