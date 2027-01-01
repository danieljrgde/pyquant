# Two stocks in one stream

A stream can hold as many stocks as you like. Each bar knows which one it belongs to, and the stream sorts them by time.

## Add them in a loop

Here are three made-up stocks. One loop goes through the tables, and the other through the rows:

```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

tables = {"AAA": make_prices(1), "BBB": make_prices(3), "CCC": make_prices(5)}

stream = EventStream()
for symbol, table in tables.items():
	for row in table.itertuples():
		stream.add(
			Bar(
				instrument=Stock(symbol=symbol),
				timestamp=row.Index,
				open=row.open,
				high=row.high,
				low=row.low,
				close=row.close,
				volume=row.volume,
			)
		)
```

The bars of all stocks are mixed now, ordered by day:

```python
for bar in list(stream)[:5]:
	print(bar.timestamp.date(), bar.symbol, bar.close)
```

```text
2022-01-03 AAA 100.53
2022-01-03 BBB 102.94
2022-01-03 CCC 98.92
2022-01-04 AAA 101.73
2022-01-04 BBB 99.36
```

## One strategy for all

`on_bar` is called for each of them, and `bar.symbol` tells you which one it is. A strategy that always uses `bar.symbol` and `bar.instrument` works for any number of stocks:

```python
from pyquant import Backtest, Broker, Strategy


class AboveAverage(Strategy):
	"""Holds each stock while it's above its 50-day average."""

	def on_bar(self, bar: Bar) -> None:
		closes = [b.close for b in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return
		held = self.portfolio.quantity_held(bar.symbol)
		average = sum(closes) / 50
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.total_equity * 0.3 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)


results = Backtest(AboveAverage(), Broker(cash=100_000)).run(stream)
print(results)
print(results.trades_table.groupby("symbol")["pnl"].sum().round(0).to_dict())
```

```text
BacktestResults(total_return=71.77%, sharpe_ratio=2.05, max_drawdown=-6.55%, closed_trades=54)
{'AAA': 16621.0, 'BBB': 32983.0, 'CCC': 20125.0}
```

Don't be too impressed. These prices are made up, and we picked three that rise.

Two things changed from the version with one stock:

- **The money is shared.** Each stock gets 30% of `total_equity`. If the first one took all the cash, nothing would be left for the others.
- **Checks are per symbol.** `if self.portfolio.positions` would mean "if I hold anything at all". You want `quantity_held(bar.symbol)`, and `self.broker.open_orders(bar.symbol)`.

## Notes per symbol

If your strategy remembers something, it needs one note for each stock. A dictionary does that:

```python
from collections import defaultdict


class CountRises(Strategy):
	def on_start(self) -> None:
		self.rises = defaultdict(int)

	def on_bar(self, bar: Bar) -> None:
		if bar.close > bar.open:
			self.rises[bar.symbol] += 1

	def on_end(self) -> None:
		print(dict(self.rises))


results = Backtest(CountRises(), Broker(cash=10_000)).run(stream)
```

```text
{'AAA': 378, 'BBB': 390, 'CCC': 373}
```

## A trap

When `on_bar` runs for AAA, today's bars of BBB and CCC may not have arrived yet. Have a look at the last known prices on the first two days:

```python
class ShowPrices(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if bar.timestamp <= tables["AAA"].index[1]:
			known = {symbol: round(price, 2) for symbol, price in self.market.prices.items()}
			print(bar.timestamp.date(), bar.symbol, known)


results = Backtest(ShowPrices(), Broker(cash=10_000)).run(stream)
```

```text
2022-01-03 AAA {'AAA': 100.53}
2022-01-03 BBB {'AAA': 100.53, 'BBB': 102.94}
2022-01-03 CCC {'AAA': 100.53, 'BBB': 102.94, 'CCC': 98.92}
2022-01-04 AAA {'AAA': 101.73, 'BBB': 102.94, 'CCC': 98.92}
2022-01-04 BBB {'AAA': 101.73, 'BBB': 99.36, 'CCC': 98.92}
2022-01-04 CCC {'AAA': 101.73, 'BBB': 99.36, 'CCC': 97.15}
```

Look at the fourth line. AAA already has today's price, and the other two still have yesterday's. If you compare them now, you compare apples with yesterday's oranges. The next chapter solves this.

## Symbols that come and go

Not every stock exists for the whole time:

- **Before its first bar,** it isn't in `self.market.prices`, and `recent_bars` gives you an empty list.
- **After its last bar,** for example because the company was bought, your position stays at the last price. pyquant can't know what became of it, so sell before the data ends.

## Exercise

Change `AboveAverage` so that it uses 40% of the equity per stock. What happens when all three are above their average? Look at `results.orders_table["status_reason"]`.

:::{dropdown} Solution
```python
class TooGreedy(Strategy):
	def on_bar(self, bar: Bar) -> None:
		closes = [b.close for b in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return
		held = self.portfolio.quantity_held(bar.symbol)
		average = sum(closes) / 50
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.total_equity * 0.4 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)


results = Backtest(TooGreedy(), Broker(cash=100_000)).run(stream)
print(results.orders_table["status"].value_counts().to_dict())
print(results.orders_table["status_reason"].dropna().iloc[0])
```

```text
{'REJECTED': 233, 'FILLED': 77}
insufficient buying power: needs 39589.15 USD, 19988.54 left
```

Three times 40% is more than you have. The third order is rejected, and the strategy tries again every day.
:::

## What you learned

- One stream can hold many stocks, and `bar.symbol` tells them apart.
- Share the money, and keep notes and checks per symbol.
- In `on_bar`, other stocks may still have yesterday's price.

Next: [compare them all at once](timers.md).
