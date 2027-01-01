"""Moving average crossover, the classic first strategy.

Buy when the short-term average price rises above the long-term one, and sell when it falls
below. Run it with:

	uv run python examples/sma_crossover.py
"""

from collections.abc import Iterable
from statistics import fmean
from typing import Any

from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class SmaCrossover(Strategy):
	"""Holds a stock while its short average is above its long average."""

	def __init__(self, short: int = 20, long: int = 50) -> None:
		self.short = short
		self.long = long

	def on_bar(self, bar: Bar) -> None:
		closes = [recent.close for recent in self.recent_bars(bar.symbol, self.long)]
		if len(closes) < self.long or self.broker.open_orders():
			return

		is_rising = fmean(closes[-self.short :]) > fmean(closes)
		held = self.portfolio.quantity_held(bar.symbol)
		if is_rising and not held:
			# Orders fill at the next open, so leave room for costs and a small gap
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif not is_rising and held:
			self.sell(bar.instrument, held)


def main() -> None:
	demo = Stock(symbol="DEMO")
	stream = EventStream()
	rows: Iterable[Any] = make_prices().itertuples()  # named after the columns
	for row in rows:
		stream.add(
			Bar(
				instrument=demo,
				timestamp=row.Index,
				open=row.open,
				high=row.high,
				low=row.low,
				close=row.close,
				volume=row.volume,
			)
		)

	results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)

	for name, value in results.summary().items():
		print(f"{name:<20}{value:>12,.4f}")


if __name__ == "__main__":
	main()
