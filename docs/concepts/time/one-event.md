# One event, step by step

This page follows a single event through pyquant. Once you know these steps, you can predict exactly when an order fills, and what your strategy knows at that moment.

## The steps

```{mermaid}
%%{init: {'sequence': {'actorMargin': 12, 'width': 105}}}%%
sequenceDiagram
    participant Backtest
    participant Broker
    participant Exchange
    participant Portfolio
    participant Strategy

    Backtest->>Broker: a bar arrives
    Broker->>Exchange: can this bar fill open orders?
    Exchange-->>Broker: 10 shares at 101.50
    Broker->>Portfolio: record it, with commission
    Broker->>Portfolio: new price for the position
    Backtest->>Strategy: on_fill, on_order_update
    Backtest->>Strategy: on_bar
    Strategy->>Broker: buy or sell
    Broker-->>Strategy: the order, open or rejected
    Note over Broker,Strategy: The new order waits for a later event
    Backtest->>Broker: that was all for this moment
    Broker->>Portfolio: charge interest, record equity
    Broker->>Broker: enough margin left?
```

### 1. The broker goes first

It takes in the event before your strategy sees it. On a new day, it first closes futures and options that have expired. What comes next depends on the event:

| Event | What the broker does |
|---|---|
| A price | Updates the market, fills orders that were already waiting, and then gives your position its new value |
| A split | Changes your shares, and the quantity and prices of waiting orders |
| A dividend | Adds cash for shares you own, and takes it for shares you're short |
| An exchange rate | Converts your foreign cash and positions at the new rate |
| A timer, or your own event | Nothing |

### 2. Your strategy hears about its orders

Each fill arrives in `on_fill`, and each order that was filled, cancelled or rejected in `on_order_update`. Your portfolio already includes them.

### 3. Your strategy sees the event

Now the method with the name of the event runs, such as `on_bar`. Here you place new orders. The broker accepts or rejects them right away, but they don't fill yet.

### 4. The moment ends

Once all events with the same timestamp are through, the broker finishes up. It charges interest for what you borrowed, records your equity, and [checks your margin](../account/margin-calls.md).

## See it for yourself

This strategy only talks about what it notices. It buys on the first bar:

```python
import pandas as pd

from pyquant import Backtest, Bar, Broker, EventStream, Fill, OrderUpdate, Stock, Strategy

table = pd.DataFrame(
	{
		"date": ["2024-01-02", "2024-01-03", "2024-01-04"],
		"open": [100.0, 103.0, 104.0],
		"high": [102.0, 106.0, 105.0],
		"low": [99.0, 102.0, 101.0],
		"close": [101.0, 105.0, 102.0],
		"volume": [1_000_000, 1_000_000, 1_000_000],
	}
)
aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in table.itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.date,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)


class Talkative(Strategy):
	def on_start(self) -> None:
		print("start")

	def on_bar(self, bar: Bar) -> None:
		print(f"{bar.timestamp.date()} on_bar: open {bar.open:g}, close {bar.close:g}")
		if not self.broker.orders:
			order = self.buy(bar.instrument, 10)
			print(f"           placed an order, it's {order.status.value}")

	def on_fill(self, fill: Fill) -> None:
		held = self.portfolio.quantity_held("AAPL")
		print(
			f"{fill.timestamp.date()} on_fill: {fill.quantity:g} at {fill.price:.2f}, now holding {held:g}"
		)

	def on_order_update(self, update: OrderUpdate) -> None:
		print(f"{update.timestamp.date()} on_order_update: {update.status.value}")

	def on_end(self) -> None:
		print("end")


results = Backtest(Talkative(), Broker(cash=10_000)).run(stream)
```

```text
start
2024-01-02 on_bar: open 100, close 101
           placed an order, it's OPEN
2024-01-03 on_fill: 10 at 103.13, now holding 10
2024-01-03 on_order_update: FILLED
2024-01-03 on_bar: open 103, close 105
2024-01-04 on_bar: open 104, close 102
end
```

Three things to notice:

- The order was placed on 2 January and filled on **3 January**, at the open of 103 plus costs. It didn't fill at 101, the price the strategy saw.
- `on_fill` came **before** `on_bar` of the same day, because the fill happened at the open, and the bar is only known at the close.
- In `on_fill`, the portfolio already has the shares.

## What your strategy knows, and when

Take the bar of 3 January from above. It opens at 103 and closes at 105:

| In | Position | `self.market` price | `recent_bars` |
|---|---|---|---|
| `on_bar` on 2 January | Nothing | 101, the close of 2 January | Up to 2 January |
| `on_fill` on 3 January | 10 shares | 105, the close of 3 January | Up to 2 January |
| `on_bar` on 3 January | 10 shares | 105 | Up to 3 January |

The second row shows a limit of daily data. The fill was at the open, but the bar arrives as a whole. So in `on_fill`, the market already has the close. An order you place there can't use it to cheat, because it fills on the next bar at the earliest.

Use `fill.price` in `on_fill`, and not the market price, if you want to know what you paid.

## Orders in answer to orders

If you place an order in `on_fill`, it's treated like any other: it waits for a later event. What the broker says about it, such as a rejection, arrives once the current step is done. So a strategy that answers each rejection with a new order can't get stuck in an endless loop.

Next: [why none of this can use the future](no-look-ahead.md).
