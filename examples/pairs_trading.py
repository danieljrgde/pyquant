"""Pairs trading: bet that two related stocks return to their usual distance.

When one of them has become unusually expensive compared to the other, sell it short and buy
the other. Close both when the distance is normal again. Run it with:

	uv run python examples/pairs_trading.py
"""

from collections.abc import Iterable
from math import log
from statistics import fmean, stdev
from typing import Any

import numpy as np
import pandas as pd
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy, Timer


class PairsTrading(Strategy):
	"""Trades the distance between two stocks, not their direction."""

	def __init__(self, first: str, second: str, *, days: int = 60) -> None:
		self.first = first
		self.second = second
		self.days = days

	def on_timer(self, timer: Timer) -> None:
		first = self.recent_bars(self.first, self.days)
		second = self.recent_bars(self.second, self.days)
		if len(first) < self.days or self.broker.open_orders():
			return

		distances = [log(a.close / b.close) for a, b in zip(first, second, strict=True)]
		how_unusual = (distances[-1] - fmean(distances)) / stdev(distances)
		held = self.portfolio.quantity_held(self.first)
		if not held and abs(how_unusual) > 2:
			cheap, expensive = (second, first) if how_unusual > 0 else (first, second)
			self._open(cheap[-1], expensive[-1])
		elif held and abs(how_unusual) < 0.5:
			self._close(first[-1], second[-1])

	def _open(self, cheap: Bar, expensive: Bar) -> None:
		value = self.portfolio.total_equity * 0.9  # on each side
		self.buy(cheap.instrument, value // cheap.close)
		self.sell(expensive.instrument, value // expensive.close)

	def _close(self, *bars: Bar) -> None:
		for bar in bars:
			held = self.portfolio.quantity_held(bar.symbol)
			if held > 0:
				self.sell(bar.instrument, held)
			else:
				self.buy(bar.instrument, -held)


def make_related_prices(prices: pd.DataFrame) -> pd.DataFrame:
	"""Make up a second stock whose price drifts away from the first, but always returns."""
	rng = np.random.default_rng(5)
	distance = np.zeros(len(prices))
	for day in range(1, len(prices)):
		distance[day] = 0.93 * distance[day - 1] + rng.normal(0, 0.012)
	factor = np.exp(distance)
	return prices.assign(
		**{name: (prices[name] * factor).round(2) for name in ("open", "high", "low", "close")}
	)


def main() -> None:
	prices = make_prices(seed=2)
	stream = EventStream()
	for symbol, table in (("FIRST", prices), ("SECOND", make_related_prices(prices))):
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
	stream.add(Timer(timestamp=day) for day in prices.index)

	# Both sides together are 1.8 times the equity, so this needs leverage
	broker = Broker(cash=100_000, short_selling=True, leverage=2)
	results = Backtest(PairsTrading("FIRST", "SECOND"), broker).run(stream)

	for name, value in results.summary().items():
		print(f"{name:<20}{value:>12,.4f}")


if __name__ == "__main__":
	main()
