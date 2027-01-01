# Fill rules

A **fill model** decides when an order fills, at which price, and how much of it. The [normal rules](../../concepts/fills/index.md) suit most people. Write your own if you trade in a special way.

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

## Spread a purchase over the day

Large investors don't buy everything in the morning. They buy a little all day long, and pay about the average price. This model does the same for market orders, and leaves all others to the normal rules:

```python
from pyquant import (
	Backtest,
	BarFillModel,
	Broker,
	Fill,
	FixedSlippage,
	FixedSpread,
	Market,
	MarketEvent,
	Order,
	OrderType,
	Strategy,
)


class AveragePriceFills(BarFillModel):
	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		if not isinstance(event, Bar) or order.order_type != OrderType.MARKET:
			return super().find_fills(order, event, market)
		price = (event.open + event.high + event.low + event.close) / 4
		return [
			Fill(
				order_id=order.order_id,
				instrument=order.instrument,
				side=order.side,
				quantity=order.remaining_quantity,
				price=price,
				timestamp=event.timestamp,
			)
		]


class BuyOnce(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)


model = AveragePriceFills(FixedSpread(), FixedSlippage())
for name, broker in {
	"normal ": Broker(cash=10_000),
	"average": Broker(cash=10_000, fill_model=model),
}.items():
	fill = Backtest(BuyOnce(), broker).run(stream).fills[0]
	print(name, f"{fill.price:.3f}")
```

```text
normal  99.304
average 99.170
```

## What goes in, and what comes out

`find_fills` is called for each open order, whenever something happens to its stock:

| It gets | Which is |
|---|---|
| `order` | The order, with its `remaining_quantity` |
| `event` | What just happened, such as a bar |
| `market` | The current prices, books and volumes |

Return one of these:

- **A list of fills.** An empty list means that the event didn't reach the order's price.
- **`None`,** if the event gives the order no chance at all. An example is a trade, if your model only looks at bars. Orders that must fill immediately then keep waiting.

Money isn't your concern here. The broker checks each fill before it accepts it.

## Exercise

Write a model in which market orders fill at the **close** of the bar instead of the open.

:::{dropdown} Solution
```python
class CloseFills(BarFillModel):
	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		if not isinstance(event, Bar) or order.order_type != OrderType.MARKET:
			return super().find_fills(order, event, market)
		return [
			Fill(
				order_id=order.order_id,
				instrument=order.instrument,
				side=order.side,
				quantity=order.remaining_quantity,
				price=event.close,
				timestamp=event.timestamp,
			)
		]


model = CloseFills(FixedSpread(), FixedSlippage())
fill = Backtest(BuyOnce(), Broker(cash=10_000, fill_model=model)).run(stream).fills[0]
print(fill.timestamp.date(), fill.price, prices["close"].iloc[1])
```

```text
2022-01-04 98.93 98.93
```

The order still fills on the day *after* you placed it. The backtest decides that, and not the model, so you can't look into the future by accident.
:::

## What you learned

- A fill model returns the fills for an order and an event.
- Use `super()` for everything you don't want to change.
- The broker still checks the money, and the backtest the time.

Next: [trade something new](instruments.md).
