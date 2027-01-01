# Price gaps

Prices don't always move in small steps. After the close, a company reports bad numbers. It closed at 98, and opens at 90. Between the two, nobody could trade. That's a **gap**.

```{eval-rst}
.. plot:: figures/mechanics.py price_gap
   :alt: Four days. After the second, the price jumps down over the stop at 95, and the shares are sold at the next open of 90.
```

:::{dropdown} The two helpers of this page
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


from pyquant import Backtest, Broker, Strategy


class OneOrder(Strategy):
	def __init__(self, quantity: float, **options: object) -> None:
		self.quantity = quantity
		self.options = options

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, self.quantity, **self.options)


def show_fills(bars: list[Bar], broker: Broker, quantity: float = 10, **options: object) -> None:
	"""Place one order on the first bar, and print what it got."""
	results = Backtest(OneOrder(quantity, **options), broker).run(bars)
	for fill in results.fills:
		day = fill.timestamp.date()
		print(f"{day}: {fill.quantity:g} at {fill.price:.3f}, commission {fill.commission:.2f}")
	if not results.fills:
		print("nothing")
```
:::

## A gap against you

You want to buy once the price reaches 102. It closes at 100, and opens at 106:

```python
jump_up = [
	make_bar("2024-01-02", 99, 101, 98, 100),
	make_bar("2024-01-03", 106, 108, 105, 107),
	make_bar("2024-01-04", 107, 108, 101, 102),
]
show_fills(jump_up, Broker(cash=10_000), stop_price=102)
```

```text
2024-01-03: 10 at 106.133, commission 1.06
```

You pay 106 plus costs, and not 102. At 102, there was nobody to buy from.

## A gap in your favor

You want to buy at 98 or cheaper. The price opens at 94:

```python
jump_down = [
	make_bar("2024-01-02", 99, 101, 98.5, 100),
	make_bar("2024-01-03", 94, 96, 93, 95),
]
show_fills(jump_down, Broker(cash=10_000), limit_price=98)
```

```text
2024-01-03: 10 at 94.000, commission 0.94
```

You get 94. A limit means "or better", and here the market was better.

## With a limit on the stop

A stop-limit says: buy above 102, but never pay more than 103. The open at 106 is too expensive, so the order waits. One day later, the price comes back:

```python
show_fills(jump_up, Broker(cash=10_000), stop_price=102, limit_price=103)
```

```text
2024-01-04: 10 at 103.000, commission 1.03
```

If it had never come back, you'd have nothing. For a purchase, that's fine. As a protection against a loss, it's dangerous: you'd still hold the stock while it falls on.

## Why this matters

If a backtest sells at the stop price after a gap, it hides the worst days. Those are exactly the days that decide whether you can sleep. Expect some of your stops to lose more than planned.

Next: [orders placed during a bar](during-a-bar.md).
