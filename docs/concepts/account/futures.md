# Futures in your account

You don't pay for a future. So it can't be counted like a stock, whose whole value belongs to you. Only the **change** since you bought it counts:

$$
\text{equity} = \text{cash} + \text{contracts} \times \text{size} \times (\text{price} - \text{entry price})
$$

## Compared with a stock

You have 20,000, and the price goes from 100 to 105. Once you own 100 shares, and once one contract with a size of 100:

| | 100 shares | One future |
|---|---|---|
| Cash after buying | 10,000 | 20,000 |
| Value of the position at 100 | 10,000 | 0 |
| Value at 105 | 10,500 | 500 |
| Equity at 105 | **20,500** | **20,500** |

The gain is the same. But the future leaves the cash in your account, and only sets a small part of your equity aside as margin. So you can hold much more with the same money, and lose much more as well.

```python
from pyquant import (
	Backtest,
	Bar,
	Broker,
	FixedSlippage,
	FixedSpread,
	Future,
	Strategy,
)

contract = Future(symbol="FUT", contract_size=100, initial_margin=1_000)


class HoldOne(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 1)
		p = self.portfolio
		print(
			f"price {bar.close:g}: cash {p.cash:,.0f}, equity {p.total_equity:,.0f},"
			f" margin used {p.margin_used:,.0f}"
		)


bars = [
	Bar(instrument=contract, timestamp=day, open=p, high=p, low=p, close=p, volume=1e6)
	for day, p in {"2024-01-02": 100, "2024-01-03": 100, "2024-01-04": 105}.items()
]
free = {"commission": [], "spread": FixedSpread(0), "slippage": FixedSlippage(0)}
results = Backtest(HoldOne(), Broker(cash=20_000, **free)).run(bars)
```

```text
price 100: cash 20,000, equity 20,000, margin used 0
price 100: cash 20,000, equity 20,000, margin used 1,000
price 105: cash 20,000, equity 20,500, margin used 1,000
```

## When the profit becomes cash

When you close the contract, or when it [ends](expiry.md). Real exchanges do it every evening: they pay out gains and take losses. The equity is the same in both cases, because it includes the open profit at any time.

## The margin

| The future has | To open one contract | To keep it |
|---|---|---|
| `initial_margin` and `maintenance_margin` | The first | The second |
| Only `initial_margin` | That | Half of it |
| Neither | Its full value / `leverage` | Half of that |

With fixed margins, `leverage` doesn't matter. The exchange decides, and not your broker.

Next: [how a contract ends](expiry.md).
