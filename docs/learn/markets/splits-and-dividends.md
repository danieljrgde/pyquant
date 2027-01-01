# Splits and dividends

Sometimes, the company itself changes what you own:

- In a **split**, each share becomes several. In a 2-for-1 split, you have twice as many shares, each worth half. You're neither richer nor poorer.
- A **dividend** is money that the company pays you for each share. The share price falls by about the same amount.

Both make the price jump, without anyone having lost a cent. A strategy that only looks at prices would panic.

## First look at your data

This matters more than it seems. Most free data is already **adjusted**: old prices were changed so that the jumps are gone.

| Your prices are | Then |
|---|---|
| Adjusted for splits and dividends | Add nothing |
| Adjusted for splits only | Add `Dividend` events |
| Not adjusted | Add `Split` and `Dividend` events |

If you add events for something that's already in the prices, it counts twice. With yfinance, `auto_adjust=True` adjusts for both, and `auto_adjust=False` for splits only.

## Add the events

Here is a stock with one of each. The price halves on 4 January, because of a split:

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
from pyquant import Backtest, Broker, Dividend, Split, Strategy


class HoldTen(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10)

	def on_split(self, split: Split) -> None:
		self.show("Split")

	def on_dividend(self, dividend: Dividend) -> None:
		self.show("Dividend")

	def show(self, what: str) -> None:
		held = self.portfolio.quantity_held("AAPL")
		print(f"{what}: {held:g} shares, {self.portfolio.cash:,.2f} cash")


events = [
	make_bar("2024-01-02", 100, 100, 100, 100),
	make_bar("2024-01-03", 100, 100, 100, 100),
	Split(timestamp="2024-01-04", symbol="AAPL", ratio=2),
	make_bar("2024-01-04", 50, 50, 50, 50),
	Dividend(timestamp="2024-01-05", symbol="AAPL", amount_per_share=0.25),
	make_bar("2024-01-05", 50, 50, 50, 50),
]
results = Backtest(HoldTen(), Broker(cash=10_000, commission=[])).run(events)
```

```text
Split: 20 shares, 8,998.75 cash
Dividend: 20 shares, 9,003.75 cash
```

After the split, you have 20 shares instead of 10. The dividend paid 20 × 0.25 = 5 dollars.

Give a split or dividend the time of the **first bar that shows its effect**. pyquant always handles it before that bar.

## What a split changes

Everything that depends on the old price is converted:

- your position, and what you paid for it,
- your open orders, with their prices and quantities,
- the bars that `recent_bars` returns, so an average doesn't jump.

If you keep prices in notes of your own, convert them yourself in `on_split`.

## If you're short

Then you owe the dividend: it's taken from your cash. That's one reason why [short selling](short-selling.md) is expensive.

## Load them from a table

Dividends usually come as a table of dates and amounts. The loop is the same as for prices:

```python
import pandas as pd

from pyquant import EventStream

payments = pd.Series({"2024-02-09": 0.24, "2024-05-10": 0.25, "2024-08-12": 0.25})

stream = EventStream()
for day, amount in payments.items():
	stream.add(Dividend(timestamp=day, symbol="AAPL", amount_per_share=amount))
print(len(list(stream)), "dividends")
```

```text
3 dividends
```

## Exercise

What happens if you forget the split event, and only the price halves? Run it again without, and compare the total return.

:::{dropdown} Solution
```python
class JustHold(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10)


for name, chosen in {
	"with the split": events,
	"without it": [event for event in events if not isinstance(event, Split)],
}.items():
	results = Backtest(JustHold(), Broker(cash=1_100, commission=[])).run(chosen)
	print(f"{name}: {results.total_return:.1%}")
```

```text
with the split: 0.3%
without it: -45.3%
```

Without it, a harmless split looks like a crash.
:::

## What you learned

- Find out whether your data is adjusted before you add events.
- A split converts your position, orders and recent bars.
- A dividend is paid in cash, and a short pays it.

Next: [trade in another currency](currencies.md).
