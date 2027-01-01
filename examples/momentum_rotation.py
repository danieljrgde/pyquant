"""Momentum rotation: hold the strongest stocks, and choose again every month.

Rank six stocks by their return over the last 120 days, and hold the best two in equal
parts. Run it with:

	uv run python examples/momentum_rotation.py
"""

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy, Timer


class MomentumRotation(Strategy):
	"""Holds the stocks that rose the most, in equal parts."""

	def __init__(self, symbols: list[str], *, days: int = 120, hold: int = 2) -> None:
		self.symbols = symbols
		self.days = days
		self.hold = hold

	def on_timer(self, timer: Timer) -> None:
		bars = {symbol: self.recent_bars(symbol, self.days) for symbol in self.symbols}
		if any(len(recent) < self.days for recent in bars.values()):
			return
		returns = {symbol: recent[-1].close / recent[0].close for symbol, recent in bars.items()}
		best = sorted(returns, key=returns.__getitem__, reverse=True)[: self.hold]
		value_each = self.portfolio.total_equity * 0.98 / self.hold

		# Sell first, because that money can then pay for what you buy
		changes = {}
		for symbol, recent in bars.items():
			wanted = value_each // recent[-1].close if symbol in best else 0
			changes[symbol] = wanted - self.portfolio.quantity_held(symbol)
		for symbol, change in sorted(changes.items(), key=lambda item: item[1]):
			instrument = bars[symbol][-1].instrument
			if change < 0:
				self.sell(instrument, -change)
			elif change > 0:
				self.buy(instrument, change)


def main() -> None:
	prices = {f"STOCK{seed}": make_prices(seed) for seed in range(1, 7)}
	days = pd.DatetimeIndex(prices["STOCK1"].index)
	month_ends = days[days.month != (days + pd.offsets.BDay()).month]

	stream = EventStream()
	for symbol, table in prices.items():
		rows: Iterable[Any] = table.itertuples()  # named after the columns
		for row in rows:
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
	stream.add(Timer(timestamp=day) for day in month_ends)

	strategy = MomentumRotation([*prices])
	results = Backtest(strategy, Broker(cash=100_000)).run(stream)

	for name, value in results.summary().items():
		print(f"{name:<20}{value:>12,.4f}")


if __name__ == "__main__":
	main()
