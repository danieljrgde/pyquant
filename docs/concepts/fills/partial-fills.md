# Partial fills

You can't buy more than others sell. By default, your orders get at most **10% of the volume** of each bar or trade. The rest waits for the next one.

```{eval-rst}
.. plot:: figures/mechanics.py volume_limit
   :alt: An order for 20,000 shares. On day 2 it gets 6,000, a tenth of the volume. On day 3 it gets 12,000 and on day 4 the last 2,000, each at a different price.
```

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

## The limit is shared

The 10% are for all your orders for a symbol **together**. Older ones go first. Here, two orders for 8 shares meet a volume of 100, so there are 10 shares per day:

```python
from pyquant import Backtest, Broker, Strategy

days = [make_bar(f"2024-01-0{day}", 100, 101, 99, 100, volume=100) for day in range(2, 6)]


class TwoOrders(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.first = self.buy(bar.instrument, 8)
			self.second = self.buy(bar.instrument, 8)
		first, second = self.first.filled_quantity, self.second.filled_quantity
		print(f"{bar.timestamp.date()}  first {first:g}, second {second:g}")


results = Backtest(TwoOrders(), Broker(cash=10_000)).run(days)
```

```text
2024-01-02  first 0, second 0
2024-01-03  first 8, second 2
2024-01-04  first 8, second 8
2024-01-05  first 8, second 8
```

## What a partly filled order does

- It stays `OPEN`. `filled_quantity` and `remaining_quantity` say how far it is.
- `on_fill` is called for each part, and `on_order_update` once, when it's complete.
- You can cancel the rest. What you got stays yours.
- The position's `avg_entry_price` is the average of all parts, weighted by their size.

## All or nothing

| You want | `time_in_force` | If there isn't enough |
|---|---|---|
| As much as possible, but only now | `IOC` | You get a part, and the rest is cancelled |
| All of it now, or nothing | `FOK` | The whole order is cancelled |

## Details

- **The unit must match.** The volume has to count the same as your orders: shares, contracts or lots.
- **Parts aren't rounded,** so you can get a fraction of a share.
- **A bar without volume fills nothing,** and pyquant warns about it. If your data has no volumes at all, use `Broker(volume_limit=None)`.
- **For a serious test,** 1% to 5% is more honest than 10%.

Next: [waiting in line](order-books.md).
