# The life of an order

An order goes through a few states, from the moment you place it until nothing more can happen to it.

```{mermaid}
stateDiagram-v2
    direction LR
    [*] --> PENDING
    PENDING --> OPEN: placed
    PENDING --> REJECTED
    OPEN --> FILLED
    OPEN --> CANCELLED
    OPEN --> REJECTED
```

| Status | Meaning |
|---|---|
| `PENDING` | Created, but not placed yet |
| `OPEN` | Waiting at the exchange. Part of it may be filled already |
| `FILLED` | All of it was filled |
| `CANCELLED` | Stopped by you, by the broker, or because its time was over |
| `REJECTED` | Refused, when you placed it or when it would have filled |

The last three are final. An order never comes back from them, so to try again, you place a new one.

`self.buy` and `self.sell` create and place the order in one step, so you never see `PENDING` when you use them.

## Following an order

Both methods return the order. It's a live object: keep it, and it always tells you how things stand.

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

```python
from pyquant import Backtest, Broker, Strategy


class Patient(Strategy):
	def on_start(self) -> None:
		self.order = None

	def on_bar(self, bar: Bar) -> None:
		if self.order is None:
			self.order = self.buy(bar.instrument, 50, limit_price=97)
		print(bar.timestamp.date(), self.order.status.value, self.order.filled_quantity)


first_days = [bar for bar in stream if bar.timestamp <= prices.index[9]]
results = Backtest(Patient(), Broker(cash=10_000)).run(first_days)
```

```text
2022-01-03 OPEN 0.0
2022-01-04 OPEN 0.0
2022-01-05 OPEN 0.0
2022-01-06 OPEN 0.0
2022-01-07 OPEN 0.0
2022-01-10 OPEN 0.0
2022-01-11 OPEN 0.0
2022-01-12 OPEN 0.0
2022-01-13 OPEN 0.0
2022-01-14 FILLED 50.0
```

These fields answer most questions:

| Field | Tells you |
|---|---|
| `status` | Where it stands |
| `status_reason` | Why it was rejected or cancelled, or why the broker placed it |
| `filled_quantity`, `remaining_quantity` | How much you got, and how much is missing |
| `order_type` | What traders call it: market, limit, stop... |
| `parent_id` | For the exits of a bracket: the order they belong to |

## Rejected or cancelled?

- **Rejected** means that you got nothing, because the broker refused it. Usually the money wasn't enough.
- **Cancelled** means that it was accepted, but stopped before it was complete. Part of it can be filled.

The reason is always in words. [](../../troubleshooting.md) explains each of them. A rejected order doesn't stop the backtest, just as it wouldn't stop a trading day.

## Who can end an order

| Who | When | `status_reason` |
|---|---|---|
| You | You call `self.cancel(order)` | `cancelled by the strategy` |
| Time | Its [time in force](../../learn/orders/waiting-and-cancelling.md) is over | `expired (DAY)` and similar |
| The broker | The money isn't enough | `insufficient buying power: ...` |
| The broker | A [margin call](../account/margin-calls.md) closes the position | `margin call` |
| The broker | A bracket's other exit was filled | `OCO: counterpart filled` |
| The broker | An exit was filled before the entry was complete | `bracket exit filled` |
| The broker | The contract [ended](../account/expiry.md) | `the contract expired` |

If you cancel an order whose symbol has no price yet at this moment, it stays `OPEN` until the [moment is over](../time/order-of-events.md#what-this-means-for-on-bar). A price that arrives until then can still fill it.

OCO stands for "one cancels the other".

## Building an order yourself

`self.buy` covers almost everything. If you want to prepare an order and place it later, build an {py:class}`~pyquant.Order`:

```python
from pyquant import Order, OrderSide


class Prepared(Strategy):
	def on_start(self) -> None:
		self.order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10, limit_price=97)
		print(self.order.status.value, self.order.order_type.value)

	def on_bar(self, bar: Bar) -> None:
		if self.order.status.value == "PENDING":
			self.broker.place_order(self.order)
			print(self.order.status.value)


results = Backtest(Prepared(), Broker(cash=10_000)).run(first_days)
```

```text
PENDING limit
OPEN
```

An order that makes no sense, such as one with a negative quantity, raises an error when you create it.

## Without a strategy

A broker works on its own too, which is handy for trying things out. `process` takes in one event:

```python
broker = Broker(cash=10_000)
first_bar, second_bar, *_ = first_days
broker.process(first_bar)

order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10)
broker.place_order(order)
broker.process(second_bar)
print(order.status.value, broker.portfolio.quantity_held("AAPL"))
```

```text
FILLED 10.0
```

In a strategy, never call `process` yourself. The backtest does it for you.

Next: [when the broker says no](money-checks.md).
