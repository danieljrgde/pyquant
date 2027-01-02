# Instruments

An **instrument** is anything you can trade. pyquant knows {py:class}`~pyquant.Stock`, {py:class}`~pyquant.ETF`, {py:class}`~pyquant.SpotCrypto`, {py:class}`~pyquant.ForexPair`, {py:class}`~pyquant.Future` and {py:class}`~pyquant.Option`. If yours works differently, describe it.

## Which one to start from

| You trade | Start from |
|---|---|
| Something you own after buying it | {py:class}`~pyquant.Spot` |
| A contract with a size and a last day | {py:class}`~pyquant.Derivative` |

## A bond

The price of a bond is quoted in percent. 98.5 means 985 dollars for a bond of 1,000. So a price change of 1 is worth 10 dollars:

```python
from pyquant import Backtest, Bar, Broker, Spot, Strategy


class Bond(Spot):
	coupon: float  # yearly interest, for your own use

	@property
	def multiplier(self) -> float:
		return 10.0


bond = Bond(symbol="US10Y", coupon=0.04)
print(bond.value(quantity=5, price=98.5))
```

```text
4925.0
```

Facts such as `coupon` are checked when you create it, like for your own events. Forget it, and you get an error.

Everything else works at once:

```python
class BuyBonds(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 5)


bars = [
	Bar(instrument=bond, timestamp=day, open=p, high=p, low=p, close=p, volume=1e6)
	for day, p in {"2024-01-02": 98.5, "2024-01-03": 98.5, "2024-01-04": 99.5}.items()
]
results = Backtest(BuyBonds(), Broker(cash=10_000, commission=[])).run(bars)
print(f"{results.equity_curve.iloc[-1] - results.equity_curve.iloc[1]:.2f}")
```

```text
50.00
```

The price rose by 1, and five bonds gained 50 dollars.

## What you can change

| Write your own | To change |
|---|---|
| `multiplier` | What a price change of 1 is worth |
| `is_paid_upfront` | Whether you pay the full value when you buy |
| `margin_to_open`, `margin_to_keep` | How much equity a position needs |
| `is_same_as` | Which differences are fine between an order's instrument and the one in your data |
| `is_expired`, `settlement_price` | When a contract ends, and what it pays |

## Exercise

Create an instrument `Barrel` for oil that you own, in which one unit is 42 gallons and the price is per gallon. What are 10 of them worth at 2.50?

:::{dropdown} Solution
```python
class Barrel(Spot):
	@property
	def multiplier(self) -> float:
		return 42.0


print(Barrel(symbol="OIL").value(quantity=10, price=2.50))
```

```text
1050.0
```
:::

## What you learned

- Start from `Spot` for things you own, and from `Derivative` for contracts.
- `multiplier` says what a price change is worth.
- Extra facts are checked for you.

Next: [read very large files](large-files.md).
