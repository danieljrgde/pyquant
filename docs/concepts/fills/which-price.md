# Which price you get

A bar shows only four prices of a whole day. Your order has to fill at one of the prices in between, and pyquant has to find out which.

| Order | Fills when | At |
|---|---|---|
| Market | The next bar opens | The open, plus costs |
| Limit | The bar touches the limit | The limit, or the open if that's better |
| Stop | The bar touches the stop | The stop, or the open if the price jumped past it, plus costs |
| Stop-limit | The bar touches the stop, and the limit allows that price | The stop, or the open if the price jumped past it |
| Trailing stop | Like a stop, at the level it has reached | The same |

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

## Try each one

All orders are placed on 2 January. On the next day, the price opens at 100, goes down to 97 and up to 104:

```python
bars = [
	make_bar("2024-01-02", 99, 101, 98, 100),
	make_bar("2024-01-03", 100, 104, 97, 103),
	make_bar("2024-01-04", 103, 105, 102, 104),
]

show_fills(bars, Broker(cash=10_000))
show_fills(bars, Broker(cash=10_000), limit_price=98)
show_fills(bars, Broker(cash=10_000), stop_price=102)
show_fills(bars, Broker(cash=10_000), limit_price=96)
```

```text
2024-01-03: 10 at 100.125, commission 1.00
2024-01-03: 10 at 98.000, commission 0.98
2024-01-03: 10 at 102.128, commission 1.02
nothing
```

1. **Market:** the open of 100, plus 0.125 for [spread and slippage](costs.md).
2. **Limit 98:** the day went down to 97, so it passed 98 on its way. You pay exactly 98.
3. **Stop 102:** the day went up to 104, so it passed 102. Then the order is a market order, and pays costs.
4. **Limit 96:** the price never got there.

## Why the limit and not the low

On that day, somebody bought at 97. Why don't you, with your limit at 98? Because your order was already waiting. When the price fell to 98, it was filled right there. Nobody gives you a better price than the one you offered, just because it gets cheaper later.

Except at the open: if the day *starts* at 95, that's the first price there is, and you get it. That's the topic of the [next page](price-gaps.md).

## Is touching enough?

When the low of the day is exactly your limit, pyquant fills your order. In reality, others may have been in line before you. To be stricter, move your limits a little, or use [order books](order-books.md), where pyquant knows the line.

## On single trades

If your data has trades but no quotes, an order fills around the price of each trade. Bid and ask are estimated from it in the same way, and the volume limit counts the size of each trade.

Next: [when the price jumps](price-gaps.md).
