# Short selling

You think a stock will fall. Can you earn from that? Yes: borrow a share, sell it now, and buy it back later for less.

| | You | Money |
|---|---|---|
| Today | Borrow a share and sell it | +160 |
| A month later | Buy one, and give it back | −140 |
| | Your profit | 20 |

This is called **short selling**, or being **short**. If you own something, you're **long**.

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

## Switch it on

By default, you can't sell what you don't have. Set `short_selling=True`, and then just sell:

```python
from pyquant import Backtest, Broker, Strategy

days = prices.index


class ShortForAMonth(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.timestamp == days[380]:
			self.sell(bar.instrument, 50)  # opens a short
		elif bar.timestamp == days[400]:
			self.buy(bar.instrument, 50)  # closes it


results = Backtest(ShortForAMonth(), Broker(cash=10_000, short_selling=True)).run(stream)
(trade,) = results.closed_trades
print(f"{trade.quantity:g} shares")
print(f"sold at {trade.entry_price:.2f}, bought back at {trade.exit_price:.2f}")
print(f"profit {trade.pnl:,.2f}")
```

```text
-50 shares
sold at 159.42, bought back at 138.64
profit 1,023.97
```

A short is a position with a **negative** quantity. So `quantity_held` returns −50, and `if held > 0` and `if held < 0` tell you in which direction you are.

Without the setting, the order would be rejected, and its `status_reason` says why.

## The danger

If you buy a stock, you can lose what you paid, and no more. If you're short, there's no limit, because a price can rise and rise:

| The price goes from 100 to | You bought: | You're short: |
|---|---|---|
| 0 | −100 | +100 |
| 50 | −50 | +50 |
| 200 | +100 | −100 |
| 500 | +400 | −400 |

So always plan the exit. A bracket works for shorts too, with the prices the other way round: `self.sell(aapl, 10, take_profit=90, stop_loss=105)`.

## From long to short

If you sell more than you hold, one order does both. It closes what you have, and opens a short with the rest:

```python
class Flip(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.timestamp == days[0]:
			self.buy(bar.instrument, 30)
		elif bar.timestamp == days[10]:
			self.sell(bar.instrument, 50)
		elif bar.timestamp == days[11]:
			print(self.portfolio.quantity_held(bar.symbol))


results = Backtest(Flip(), Broker(cash=10_000, short_selling=True)).run(stream)
```

```text
-20.0
```

## What it costs

- **A fee for borrowing,** `borrow_fee`: 1% of the value per year by default. For shares that many want to short, it can be 20% or more.
- **Dividends.** You owe them to the person you borrowed from.

Two things are easier here than in reality. The broker always finds shares for you to borrow, and nobody asks for them back.

You also need enough equity as a safety. That's [margin](margin.md), the next chapter.

## Exercise

Change the strategy from [Part 2](../first-strategy/remembering-prices.md): hold the stock while it's above its 50-day average, and be **short** while it's below. Use half of your money.

:::{dropdown} Solution
```python
class LongOrShort(Strategy):
	def on_bar(self, bar: Bar) -> None:
		closes = [b.close for b in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return
		size = self.portfolio.total_equity * 0.5 // bar.close
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > sum(closes) / 50 and held <= 0:
			self.buy(bar.instrument, size - held)
		elif bar.close < sum(closes) / 50 and held >= 0:
			self.sell(bar.instrument, size + held)


results = Backtest(LongOrShort(), Broker(cash=10_000, short_selling=True)).run(stream)
trades = results.trades_table
print(f"from longs:  {trades[trades['quantity'] > 0]['pnl'].sum():,.0f}")
print(f"from shorts: {trades[trades['quantity'] < 0]['pnl'].sum():,.0f}")
```

```text
from longs:  1,512
from shorts: -961
```

`size - held` closes the short and opens the long in one order, because `held` is negative then.
:::

## What you learned

- Sell without holding anything, and you're short. The quantity is negative.
- Losses have no limit, so plan the exit.
- You pay a fee and the dividends.

Next: [trade with borrowed money](margin.md).
