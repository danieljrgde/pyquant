"""Breakout with a bracket: buy strength, and decide on both exits in advance.

Buy when the price closes above its highest point of the last 20 days. Each trade ends at a
profit of 10% or a loss of 5%, and risks 1% of the account. Run it with:

	uv run python examples/breakout.py
"""

from collections.abc import Iterable
from typing import Any

from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class Breakout(Strategy):
	"""Buys new highs, with a take-profit and a stop-loss on every trade."""

	def __init__(self, days: int = 20, *, risk: float = 0.01) -> None:
		self.days = days
		self.risk = risk

	def on_bar(self, bar: Bar) -> None:
		*earlier, today = self.recent_bars(bar.symbol, self.days + 1)
		if len(earlier) < self.days or self.portfolio.positions or self.broker.open_orders():
			return
		if today.close <= max(day.high for day in earlier):
			return

		stop_loss = today.close * 0.95
		loss_per_share = today.close - stop_loss
		quantity = self.portfolio.total_equity * self.risk // loss_per_share
		self.buy(bar.instrument, quantity, take_profit=today.close * 1.10, stop_loss=stop_loss)


def main() -> None:
	demo = Stock(symbol="DEMO")
	stream = EventStream()
	rows: Iterable[Any] = make_prices(seed=3).itertuples()  # named after the columns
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

	results = Backtest(Breakout(), Broker(cash=100_000)).run(stream)

	for name, value in results.summary().items():
		print(f"{name:<20}{value:>12,.4f}")


if __name__ == "__main__":
	main()
