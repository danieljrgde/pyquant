# Margin calls

To *open* a position, you need its full margin. To *keep* it, about half is enough. That leaves room for losses. But if your equity falls below that line, the broker closes positions, without asking you.

```{eval-rst}
.. plot:: figures/mechanics.py margin_call
   :alt: The equity falls day by day from 16,500. On day 7 it is below the 11,000 needed to keep the contract, and the broker closes the position.
```

## Where is the line?

You have 10,000 and buy 200 shares at 100, with a leverage of 2. Your debt is 10,000.

- Equity at a price $P$: $200 P - 10{,}000$
- Needed to keep it: the value divided by the leverage, and then half of that: $200 P / 4 = 50 P$

The line is where both are the same:

$$
200 P - 10{,}000 = 50 P \quad\Rightarrow\quad P = 66.67
$$

So a fall of 33% is too much. Let's see:

:::{dropdown} The helpers of this page
```python
import pandas as pd

from pyquant import (
	Backtest,
	Bar,
	Broker,
	EventStream,
	FixedSlippage,
	FixedSpread,
	Stock,
	Strategy,
)


def make_stream(closes: list[float]) -> EventStream:
	"""Bars that open where the last one closed."""
	days = pd.bdate_range("2024-01-01", periods=len(closes))
	opens = [closes[0], *closes[:-1]]
	stream = EventStream()
	for day, open_, close in zip(days, opens, closes):
		stream.add(
			Bar(
				instrument=Stock(symbol="AAPL"),
				timestamp=day,
				open=open_,
				high=max(open_, close),
				low=min(open_, close),
				close=close,
				volume=1_000_000,
			)
		)
	return stream


def open_account(**settings: object) -> Broker:
	free = {"commission": [], "spread": FixedSpread(0), "slippage": FixedSlippage(0)}
	return Broker(cash=10_000, **free, **settings)


class ShowAccount(Strategy):
	"""Trades on the first bar, and prints the account every day."""

	def __init__(self, *, buy: float = 0, short: float = 0) -> None:
		self.quantity_to_buy = buy
		self.quantity_to_short = short

	def on_bar(self, bar: Bar) -> None:
		p = self.portfolio
		print(f"price {bar.close:>4g} | cash {p.cash:>9,.0f} | equity {p.total_equity:>7,.0f}")
		if self.broker.orders:
			return
		if self.quantity_to_buy:
			self.buy(bar.instrument, self.quantity_to_buy)
		if self.quantity_to_short:
			self.sell(bar.instrument, self.quantity_to_short)
```
:::

```python
stream = make_stream([100, 100, 80, 67, 66, 66])
broker = open_account(leverage=2, interest_rate=0)
results = Backtest(ShowAccount(buy=200), broker).run(stream)
for order in results.orders:
	print(
		order.timestamp.date(), order.side.value, f"{order.quantity:g}", order.status_reason or ""
	)
```

```text
price  100 | cash    10,000 | equity  10,000
price  100 | cash   -10,000 | equity  10,000
price   80 | cash   -10,000 | equity   6,000
price   67 | cash   -10,000 | equity   3,400
price   66 | cash   -10,000 | equity   3,200
price   66 | cash     3,200 | equity   3,200
2024-01-01 BUY 200 
2024-01-05 SELL 200 margin call
```

At 67, everything is still fine. At 66, it's over.

With more leverage, the line is closer:

| Leverage | The price may fall by |
|---|---|
| 1 | 100%, there's no debt |
| 2 | 33% |
| 3 | 20% |
| 5 | 11% |
| 10 | 5% |

## What the broker does

```{mermaid}
flowchart LR
    check{"Equity too low<br/>for all positions?"} -->|yes| pick["Take the one that<br/>needs most margin"]
    pick --> close["Cancel its orders,<br/>and close it"]
    close --> enough{"Enough for<br/>the rest?"}
    enough -->|no| pick
```

1. It cancels your open orders for that position, because they could open it again.
2. It places a market order to close it. The order's `status_reason` is `margin call`, and pyquant logs a warning.
3. It goes on until your equity covers the **full** margin of the rest, and not only the smaller amount. Otherwise, the next small loss would trigger it again.

The closing order fills like any other, on the next bar and with costs. If the price jumps in between, you can lose more than you had, and your equity becomes negative. That can happen in reality too.

## When it checks

Once per moment, after all prices with the same timestamp. With daily bars, that's only at the close. If the price falls far and recovers within one day, pyquant doesn't notice, but a real broker might have closed your position.

## What borrowing costs

For each night, the broker charges:

$$
\frac{\text{loan} \times \text{interest rate} + \text{borrowed shares} \times \text{borrow fee}}{365}
$$

With a loan of 10,000 and 6%, that's 1.64 dollars per night, and three times that over a weekend. Cash from a short sale doesn't lower your loan, because the broker keeps it as a safety.

Next: [contracts that you don't pay for](futures.md).
