# Costs by hand

[Part 4 of the course](../../learn/trust/costs.md) shows why costs matter. Here you follow one order through all of them.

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

## One market order

You buy 10 shares, and the next bar opens at 100. Three things are added, one after the other:

```{mermaid}
flowchart LR
    open["Open<br/><b>100</b>"] -->|"+ half the spread<br/>0.025%"| ask["Ask<br/><b>100.025</b>"]
    ask -->|"+ slippage<br/>0.1%"| price["Your price<br/><b>100.125</b>"]
    price -->|"+ commission<br/>0.1% of 1,001.25"| fee["Fee<br/><b>1.00</b>"]
```

$$
100 \times \underbrace{1.00025}_{\text{half the spread}} \times \underbrace{1.001}_{\text{slippage}} = 100.125
$$

```python
bars = [
	make_bar("2024-01-02", 99, 101, 98, 100),
	make_bar("2024-01-03", 100, 104, 97, 103),
]
show_fills(bars, Broker(cash=10_000))
```

```text
2024-01-03: 10 at 100.125, commission 1.00
```

If you sell, both are subtracted: 100 × 0.99975 × 0.999 = 99.875. Buying and selling at the same price loses 0.25 per share, plus two commissions.

## Other ways to charge

```python
from pyquant import (
	FixedCommission,
	FixedSpread,
	PercentageCommission,
	VolumeSlippage,
)

cheap = Broker(cash=10_000, commission=FixedCommission(1.0), spread=FixedSpread(0.0002))
several = Broker(cash=10_000, commission=[FixedCommission(1.0), PercentageCommission(0.0005)])
by_size = Broker(cash=10_000, slippage=VolumeSlippage(impact=0.1))

show_fills(bars, cheap)
show_fills(bars, several)
show_fills(bars, by_size)
```

```text
2024-01-03: 10 at 100.110, commission 1.00
2024-01-03: 10 at 100.125, commission 1.50
2024-01-03: 10 at 100.025, commission 1.00
```

- {py:class}`~pyquant.PercentageCommission` is a share of the value, and {py:class}`~pyquant.FixedCommission` an amount per order. Give a list to add several up.
- {py:class}`~pyquant.VolumeSlippage` grows with your order. 10 shares out of a million are nothing, so there's hardly any.

## A fee for an order in parts

A flat fee of 1 dollar is for the whole order. If it fills in three parts, you don't pay three times. For each part, pyquant works out the fee for everything so far, and charges only what is new:

```python
small_days = [make_bar(f"2024-01-0{day}", 100, 101, 99, 100, volume=100) for day in range(2, 6)]
show_fills(small_days, Broker(cash=10_000, commission=FixedCommission(1.0)), quantity=25)
```

```text
2024-01-03: 10 at 100.125, commission 1.00
2024-01-04: 10 at 100.125, commission 0.00
2024-01-05: 5 at 100.125, commission 0.00
```

## When there are no estimates

Spread and slippage are guesses for data that doesn't show them. With quotes or order books, you see the real bid and ask, so pyquant uses those and adds nothing. Commission is always charged.

Next: [orders that are too large](partial-fills.md).
