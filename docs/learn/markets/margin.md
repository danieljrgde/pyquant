# Margin

With a **leverage** of 2, you can invest 20,000 dollars with only 10,000 of your own. The broker lends you the rest. If the price rises by 10%, you gain 20%. If it falls by 10%, you lose 20%.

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

## Borrow money

```python
from pyquant import Backtest, Broker, Strategy

days = prices.index


class UseLeverage(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 150)
		elif bar.timestamp == days[1]:
			p = self.portfolio
			print(f"equity {p.total_equity:,.0f}")
			print(f"margin {p.margin_used:,.0f} used, {p.margin_available:,.0f} available")
			print(f"cash {p.cash:,.0f}")


results = Backtest(UseLeverage(), Broker(cash=10_000, leverage=2)).run(stream)
print(f"return with leverage: {results.total_return:.0%}")
```

```text
equity 9,929
margin 7,420 used, 2,509 available
cash -4,910
return with leverage: 54%
```

You bought for about 14,900 dollars. The negative cash is your debt.

## What margin is

The broker wants to be sure that you can pay. So a part of your equity is **set aside** for each position. That part is the margin:

| Position | To open it | To keep it |
|---|---|---|
| Stocks, long or short | Value / `leverage` | Half of that |
| [Futures](futures.md) with fixed margins | `initial_margin` per contract | `maintenance_margin`, or half of the initial margin |
| Futures without them | Value / `leverage` | Half of that |
| [Options](options.md) | Full price | Half of that |

With a leverage of 2, a position of 20,000 needs 10,000 to open. To keep it, 5,000 are enough.

(margin-calls)=
## The margin call

If your equity falls below what you need to *keep* your positions, the broker doesn't ask. It closes them:

```{eval-rst}
.. plot:: figures/mechanics.py margin_call
   :alt: The equity falls day by day from 16,500. On day 7 it is below the 11,000 needed to keep the contract, and the broker closes the position.
```

This short meets a rising price:

```python
class StubbornShort(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.sell(bar.instrument, 190)


broker = Broker(cash=10_000, leverage=2, short_selling=True)
results = Backtest(StubbornShort(), broker).run(stream)
for order in results.orders:
	print(order.timestamp.date(), order.side.value, order.quantity, order.status_reason or "")
print(f"left: {results.equity_curve.iloc[-1]:,.0f}")
```

```text
2022-01-03 SELL 190.0 
2022-06-22 BUY 190.0 margin call
left: 5,656
```

The strategy placed one order. The second one came from the broker. It fills like any other, on the next bar and with costs. If the price jumps in between, you can lose more than you had.

[](../../concepts/account/margin-calls.md) works through the numbers, and shows which position goes first.

(what-borrowing-costs)=
## What borrowing costs

You pay for each night:

- `interest_rate` on borrowed money: 6% per year by default.
- `borrow_fee` on borrowed shares: 1% per year by default.

```python
print(f"{broker.portfolio.borrowing_costs:,.2f}")
```

```text
92.56
```

This lowers your cash, but it isn't part of the profit of a single trade. The broker charges it for the account as a whole.

## How much leverage is sane?

Here's another stock. It rose by about a quarter in three years, but it fell a lot on the way:

```python
class AllIn(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, self.portfolio.buying_power * 0.95 // bar.close)


other_stream = EventStream()
for row in make_prices(5).itertuples():
	other_stream.add(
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

for leverage in (1, 2, 3, 6):
	results = Backtest(AllIn(), Broker(cash=10_000, leverage=leverage)).run(other_stream)
	was_closed = any(order.status_reason == "margin call" for order in results.orders)
	note = "margin call" if was_closed else ""
	print(f"{leverage} x: {results.total_return:>6.0%}, worst {results.max_drawdown:.0%} {note}")
```

```text
1 x:    22%, worst -35% 
2 x:    28%, worst -62% 
3 x:   -63%, worst -78% margin call
6 x:   -63%, worst -67% margin call
```

Borrowing a little helped a little, and made the worst fall much worse. With more, the broker sold everything at the bottom. You were right about the stock, and still lost most of your money.

```{note}
With bars, the margin is checked at the close. If the price falls far and recovers within one bar, pyquant doesn't notice, but a real broker might have closed your position. Use shorter bars if you use a lot of leverage.
```

## Exercise

Compare a leverage of 2 with and without interest. How much does `interest_rate=0` change the result?

:::{dropdown} Solution
```python
for rate in (0.06, 0.0):
	broker = Broker(cash=10_000, leverage=2, interest_rate=rate)
	results = Backtest(AllIn(), broker).run(stream)
	print(f"interest {rate:.0%}: {results.total_return:.1%}")
```

```text
interest 6%: 63.3%
interest 0%: 80.2%
```
:::

## What you learned

- Leverage multiplies gains and losses, and the debt costs interest.
- Margin is the part of your equity that's set aside.
- If your equity gets too low, the broker sells for you.

Next: [futures](futures.md).
