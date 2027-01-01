# Cash and equity

**Cash** is the money in your account. **Equity** is what you'd have if you sold everything now:

$$
\text{equity} = \text{cash} + \sum_{\text{positions}} \text{quantity} \times \text{price}
$$

To keep the numbers round, the account here has no trading costs.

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

## Buying

Buy 60 shares at 100. The price then rises to 120:

```python
stream = make_stream([100, 100, 110, 120])
results = Backtest(ShowAccount(buy=60), open_account()).run(stream)
```

```text
price  100 | cash    10,000 | equity  10,000
price  100 | cash     4,000 | equity  10,000
price  110 | cash     4,000 | equity  10,600
price  120 | cash     4,000 | equity  11,200
```

Buying didn't change the equity. It turned 6,000 of cash into shares worth 6,000. After that, the cash stays the same, and the equity moves with the price: 4,000 + 60 × 120 = 11,200.

## Buying with borrowed money

With a leverage of 2, you can buy 150 shares for 15,000, although you have only 10,000:

```python
stream = make_stream([100, 100, 110, 90])
results = Backtest(ShowAccount(buy=150), open_account(leverage=2, interest_rate=0)).run(stream)
```

```text
price  100 | cash    10,000 | equity  10,000
price  100 | cash    -5,000 | equity  10,000
price  110 | cash    -5,000 | equity  11,500
price   90 | cash    -5,000 | equity   8,500
```

The negative cash is your debt. The price rose by 10%, and your equity by 15%. Then the price fell to 90, and the equity to 8,500: a loss of 15% where the stock lost only 10%.

Interest is switched off here to keep the numbers round.

## Selling short

A short works the other way round. You get cash now, and owe shares:

```python
stream = make_stream([100, 100, 90])
broker = open_account(short_selling=True, borrow_fee=0)
results = Backtest(ShowAccount(short=50), broker).run(stream)

position = broker.portfolio.positions["AAPL"]
print(f"{position.quantity:g} shares, worth {position.market_value:,.0f}")
```

```text
price  100 | cash    10,000 | equity  10,000
price  100 | cash    15,000 | equity  10,000
price   90 | cash    15,000 | equity  10,500
-50 shares, worth -4,500
```

The cash went **up** to 15,000, but you owe 50 shares. At first they're worth 5,000, so the equity is unchanged. When the price falls to 90, buying them back costs only 4,500, and you're 500 ahead.

The formula still holds, with a negative quantity: 15,000 − 50 × 90 = 10,500.

## What changes your cash

| Event | Cash | Equity |
|---|---|---|
| You buy or sell | Changes by the value | Only changes by the costs |
| The price moves | Stays | Changes |
| A dividend | Rises, or falls if you're short | Rises. On the same day, the price usually falls by as much |
| A split | Stays | Stays |
| A night with a loan | Falls by the interest | Falls by the interest |
| An exchange rate | Stays, in its own currency | Changes, in your base currency |

## When equity is recorded

Once per moment, after all prices with the same timestamp are in. Otherwise, half of your stocks could still have yesterday's price, and the curve would show jumps that never happened. The list of these points is `results.equity_curve`, from which [all results](../results/index.md) follow.

Next: [when is a profit real?](profit.md)
