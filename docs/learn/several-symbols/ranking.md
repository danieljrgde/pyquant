# Ranking

Now that you see all stocks at the same moment, you can put them in order. Hold the best few, and leave the rest.

:::{dropdown} Load the prices of three stocks first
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
:::

## Rank by a number

Any number will do. Here it's the return of the last 60 days:

```python
import pandas as pd

from pyquant import Backtest, Broker, Strategy, Timer

days = tables["AAA"].index
month_ends = days[days.month != (days + pd.offsets.BDay()).month]
stream.add(Timer(timestamp=day) for day in month_ends)


class ShowRanking(Strategy):
	def on_timer(self, timer: Timer) -> None:
		returns = {}
		for symbol in self.market.prices:
			recent = self.recent_bars(symbol, 60)
			if len(recent) == 60:
				returns[symbol] = recent[-1].close / recent[0].close - 1

		ranking = sorted(returns, key=returns.get, reverse=True)
		if ranking and timer.timestamp <= month_ends[6]:
			print(
				timer.timestamp.date(), [f"{symbol} {returns[symbol]:+.0%}" for symbol in ranking]
			)


results = Backtest(ShowRanking(), Broker(cash=10_000)).run(stream)
```

```text
2022-03-31 ['BBB +7%', 'AAA +0%', 'CCC -7%']
2022-04-29 ['BBB +9%', 'AAA +5%', 'CCC -8%']
2022-05-31 ['AAA +10%', 'CCC +5%', 'BBB +4%']
2022-06-30 ['BBB +24%', 'AAA +10%', 'CCC -4%']
2022-07-29 ['BBB +25%', 'CCC +22%', 'AAA +2%']
```

- Only stocks with enough history get a place. So new ones join by themselves, and old ones drop out.
- `sorted(..., key=returns.get, reverse=True)` puts the highest return first.

## Hold the best one

```python
class HoldTheBest(Strategy):
	def on_timer(self, timer: Timer) -> None:
		returns = {}
		for symbol in self.market.prices:
			recent = self.recent_bars(symbol, 60)
			if len(recent) == 60:
				returns[symbol] = recent[-1].close / recent[0].close - 1
		if not returns:
			return

		best = max(returns, key=returns.get)
		if self.portfolio.quantity_held(best):
			return  # it's still the best
		for symbol, position in self.portfolio.positions.items():
			self.sell(position.instrument, position.quantity)
		price = self.market.prices[best]
		self.buy(Stock(symbol=best), self.portfolio.total_equity * 0.97 // price)


results = Backtest(HoldTheBest(), Broker(cash=100_000)).run(stream)
print(results)
for trade in results.closed_trades[:4]:
	print(trade.instrument.symbol, trade.opened_at.date(), f"{trade.pnl:,.0f}")
```

```text
BacktestResults(total_return=-12.97%, sharpe_ratio=-0.17, max_drawdown=-40.01%, closed_trades=13)
BBB 2022-04-01 4,091
BBB 2022-07-01 9,837
CCC 2022-12-01 -3,482
BBB 2023-03-01 -13,738
```

The first trades went well, and then one large loss took it all away.

**Sell first, then buy.** Both orders are placed at the same moment, and the money from the sale isn't there yet. But pyquant knows that it's coming, and lets you spend it. In the other order, the purchase would be rejected.

## Other numbers to rank by

| Rank by | You'd hold the |
|---|---|
| Return of the last months | Strongest ("momentum") |
| The lowest return of the last days | Most beaten ("reversal") |
| The smallest daily ups and downs | Calmest ("low volatility") |
| A forecast of your own model | Most promising |

The list of stocks matters as much as the ranking. If you choose today's most famous companies, each ranking looks good. They're famous *because* they rose. [](../trust/common-traps.md#only-the-survivors) explains this.

## Exercise

Turn it around: hold the stock with the lowest return, in the hope that it recovers.

:::{dropdown} Solution
```python
class HoldTheWorst(Strategy):
	def on_timer(self, timer: Timer) -> None:
		returns = {}
		for symbol in self.market.prices:
			recent = self.recent_bars(symbol, 60)
			if len(recent) == 60:
				returns[symbol] = recent[-1].close / recent[0].close - 1
		if not returns:
			return

		worst = min(returns, key=returns.get)
		if self.portfolio.quantity_held(worst):
			return
		for symbol, position in self.portfolio.positions.items():
			self.sell(position.instrument, position.quantity)
		price = self.market.prices[worst]
		self.buy(Stock(symbol=worst), self.portfolio.total_equity * 0.97 // price)


results = Backtest(HoldTheWorst(), Broker(cash=100_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=-20.23%, sharpe_ratio=-0.32, max_drawdown=-41.64%, closed_trades=8)
```

Both lose. That's fine, because these prices are random: what a stock did in the past says nothing about what it does next. The best of yesterday isn't the best of tomorrow, and neither is the worst.
:::

## What you learned

- Rank in `on_timer`, and only stocks with enough history.
- Sell first, and the money can pay for what you buy.
- The list you choose from decides a lot.

Next: [hold several at once](rebalancing.md).
