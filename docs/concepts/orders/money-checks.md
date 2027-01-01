# The money checks

You can't spend money that you don't have. That sounds simple, but when you have several orders open, it isn't obvious what you have. The broker checks twice.

```{mermaid}
flowchart LR
    buy["You place a buy order"] --> first{"Enough, if it fills<br/>at the expected price?"}
    first -->|no| rejected["REJECTED"]
    first -->|yes| open["OPEN"]
    open --> second{"A price reaches it.<br/>Enough at the real price?"}
    second -->|yes| filled["Filled"]
    second -->|"no, nothing filled yet"| rejected
    second -->|"no, a part is filled"| cancelled["CANCELLED"]
```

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

## First check: when you place it

The real price isn't known yet, so the broker uses the best guess: the limit price, or else the stop price, or else the last price. It adds the commission, and compares that with what's left.

**Open orders count too.** Watch the second order here:

```python
from pyquant import Backtest, Broker, Strategy

first_day, second_day = prices.index[:2]


class ShowBuyingPower(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.timestamp == first_day:
			print(f"before: {self.portfolio.buying_power:,.0f}")
			first = self.buy(bar.instrument, 60)
			second = self.buy(bar.instrument, 60)
			print(f"first order:  {first.status.value}")
			print(f"second order: {second.status.value}, {second.status_reason}")
		elif bar.timestamp == second_day:
			print(f"after:  {self.portfolio.buying_power:,.0f}")


results = Backtest(ShowBuyingPower(), Broker(cash=10_000)).run(stream)
```

```text
before: 10,000
first order:  OPEN
second order: REJECTED, insufficient buying power: needs 5953.75 USD, 4046.25 left
after:  4,036
```

Nothing had been bought yet, and still the second order was rejected. By hand, with the close of 99.13:

| | |
|---|---|
| The first order costs 60 × 99.13 | 5,947.80 |
| plus 0.1% commission | 5.95 |
| Left of 10,000 | **4,046.25** |
| The second order needs the same | **5,953.75** |

## Money that's on its way

You can sell one stock and buy another in the same step, although the sale hasn't happened yet. The broker counts on its money, but only if it's **certain to come soon**:

| Open order | Counts as money already? |
|---|---|
| A market order that sells what you hold | Yes |
| A limit order that sells | No, it may never fill |
| A stop order, or the exits of a bracket | No, for the same reason |

So place the sale first, and then the purchase.

## Second check: when it fills

Between the two, the price can jump. So each fill is checked again at its real price. Here the strategy spends every cent, and the next morning the price is higher:

```python
class TooTight(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			quantity = self.portfolio.cash / (bar.close * 1.001)  # exactly all
			self.buy(bar.instrument, quantity)


results = Backtest(TooTight(), Broker(cash=10_000)).run(stream)
(order,) = results.orders
print(order.status.value, "-", order.status_reason)
```

```text
REJECTED - insufficient buying power: needs 10017.55 USD, 10000.00 left
```

That's why the examples multiply by 0.98.

## Orders that aren't checked at first

- **Sell orders.** They're only checked when they fill, because a purchase before them may fill first. If you hold too little then, and short selling is off, they're rejected.
- **Orders without a price to go by,** such as those you place in `on_start`. They're checked when they fill.

## Closing is always possible

An order that closes a position never fails for lack of money. It lowers your risk, so the broker is glad about it.

Next: [three orders that work together](inside-a-bracket.md).
