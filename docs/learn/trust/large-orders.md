# Large orders

With 1,000 dollars, you can buy almost anything at once. With 10 million, you can't. There are only so many people who want to sell on one day.

## Your share of the volume

The **volume** of a bar is how much was traded. pyquant lets your orders have at most **10%** of it. The rest waits for the next bar:

```{eval-rst}
.. plot:: figures/mechanics.py volume_limit
   :alt: An order for 20,000 shares. On day 2 it gets 6,000, a tenth of the volume. On day 3 it gets 12,000 and on day 4 the last 2,000, each at a different price.
```

Here is a small company where only about 100 shares are traded per day:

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

```python
from pyquant import Backtest, Broker, Strategy

days = [
	make_bar(f"2024-01-0{day}", 100 + day, 101 + day, 99 + day, 100 + day, volume=100)
	for day in range(2, 7)
]


class BuyTwentyFive(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 25)


results = Backtest(BuyTwentyFive(), Broker(cash=10_000)).run(days)
for fill in results.fills:
	print(fill.timestamp.date(), f"{fill.quantity:g} at {fill.price:.2f}")
```

```text
2024-01-03 10 at 103.13
2024-01-04 10 at 104.13
2024-01-05 5 at 105.13
```

It took three days, and each part cost more than the one before. In a real market, it would be even worse, because your own order would push the price up.

## Is your strategy too big?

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

The stock in our sample data is large. Let's pretend it's a small company, with a thousandth of the volume:

```python
small_company = EventStream()
for row in prices.itertuples():
	small_company.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume / 1_000,
		)
	)
```

Now run the same strategy with more and more money:

```python
from sma_crossover import SmaCrossover

for cash in (10_000, 1_000_000, 10_000_000):
	results = Backtest(SmaCrossover(), Broker(cash=cash)).run(small_company)
	print(f"{cash:>10,}: {results.total_return:>6.1%} with {len(results.fills):>3} fills")
```

```text
    10,000:  45.5% with  17 fills
 1,000,000:  25.6% with 382 fills
10,000,000:  -1.4% with 660 fills
```

With 10,000 dollars, each order fills at once. With more, the strategy needs weeks to get in, and weeks to get out again. By then, the good part of a rise may be over. A strategy that only works with small amounts isn't useless. You just need to know it.

## Settings

| Setting | Effect |
|---|---|
| `Broker(volume_limit=0.02)` | At most 2% of the volume. For small stocks, 1% to 2% is more honest |
| `Broker(volume_limit=None)` | No limit. Use it if your data has no volumes |
| `Broker(slippage=VolumeSlippage(impact=0.1))` | Large orders also pay more, not only later |

{py:class}`~pyquant.VolumeSlippage` grows with your part of the volume. If you take 5% of it with an `impact` of 0.1, you pay 0.5% more.

## Good to know

- **Fractions can appear.** 10% of 1,234 shares are 123.4. Parts aren't rounded.
- **A bar without volume fills nothing.** pyquant warns you when that happens.
- **All or nothing:** with `time_in_force=TimeInForce.FOK`, an order that's too large is cancelled instead.

[](../../concepts/fills/partial-fills.md) has the exact rules.

## Exercise

Run `SmaCrossover` on the small company with 1,000,000 dollars, and compare a volume limit of 10% with 1%.

:::{dropdown} Solution
```python
for limit in (0.10, 0.01):
	broker = Broker(cash=1_000_000, volume_limit=limit)
	results = Backtest(SmaCrossover(), broker).run(small_company)
	print(f"{limit:.0%}: {results.total_return:.1%} with {len(results.fills)} fills")
```

```text
10%: 25.6% with 382 fills
1%: -1.4% with 660 fills
```
:::

## What you learned

- Your orders get at most a share of what was traded, and the rest waits.
- Test with the money you really want to invest.
- For small stocks, use a lower limit.

Next: [did you beat doing nothing?](benchmark.md)
