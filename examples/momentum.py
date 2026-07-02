"""
Moving-average crossover strategy on synthetic OHLCV data.

Goes long when the fast SMA crosses above the slow SMA (golden cross),
closes when it crosses below (death cross). No external data needed.

Usage:
    uv run python examples/momentum.py
"""

import numpy as np
import pandas as pd
from pandas import Timestamp

from pyquant import (
	OHLCV,
	Backtest,
	Broker,
	Currency,
	FixedSlippage,
	FixedSpread,
	MarketOrder,
	OHLCVFillPolicy,
	OrderSide,
	PercentageCommission,
	Portfolio,
	Stock,
	Strategy,
)
from pyquant.core.order import Order
from pyquant.event.event import Event, MarketEvent

# -------------------------------- #
# --- SYNTHETIC DATA ------------- #
# -------------------------------- #


def generate_ohlcv(
	symbol: str,
	start: str = "2018-01-02",
	periods: int = 1500,
	seed: int = 42,
) -> list[OHLCV]:
	"""Random-walk price series with mild upward drift."""
	rng = np.random.default_rng(seed)
	instrument = Stock(symbol=symbol, currency=Currency.USD)
	log_returns = rng.normal(loc=0.0003, scale=0.015, size=periods)
	closes = 100.0 * np.exp(np.cumsum(log_returns))
	dates = pd.bdate_range(start=start, periods=periods)

	events: list[OHLCV] = []
	for i, (date, close) in enumerate(zip(dates, closes, strict=False)):
		prev_close = closes[i - 1] if i > 0 else close
		noise = float(rng.uniform(0.005, 0.02))
		high = max(prev_close, close) * (1 + noise)
		low = min(prev_close, close) * (1 - noise)
		events.append(
			OHLCV(
				instrument=instrument,
				timestamp=Timestamp(date),
				open=round(float(prev_close), 4),
				high=round(high, 4),
				low=round(low, 4),
				close=round(float(close), 4),
				volume=float(rng.integers(500_000, 5_000_000)),
			)
		)
	return events


# -------------------------------- #
# --- STRATEGY ------------------- #
# -------------------------------- #


class MACrossover(Strategy):
	"""Buy on a golden cross (fast > slow), sell on a death cross (fast < slow)."""

	def __init__(self, symbol: str, fast: int = 20, slow: int = 50) -> None:
		self.symbol = symbol
		self.fast = fast
		self.slow = slow
		self._closes: list[float] = []
		self._in_position = False

	def on_event(self, event: Event) -> None:
		if isinstance(event, OHLCV) and event.instrument.symbol == self.symbol:
			self._closes.append(event.close)

	def on_timestamp(
		self,
		ts: Timestamp,
		prices: dict[str, MarketEvent],
		portfolio: Portfolio,
		broker: Broker,
		sessions: dict,
	) -> list[Order]:
		if self.symbol not in prices or len(self._closes) <= self.slow:
			return []

		fast_now = float(np.mean(self._closes[-self.fast :]))
		fast_prev = float(np.mean(self._closes[-self.fast - 1 : -1]))
		slow_now = float(np.mean(self._closes[-self.slow :]))
		slow_prev = float(np.mean(self._closes[-self.slow - 1 : -1]))

		event = prices[self.symbol]
		instrument = event.instrument

		# Golden cross: go long
		if not self._in_position and fast_now > slow_now and fast_prev <= slow_prev:
			qty = int(portfolio.cash // event.last_price)
			if qty > 0:
				self._in_position = True
				return [
					MarketOrder(
						instrument=instrument,
						side=OrderSide.BUY,
						quantity=float(qty),
						timestamp=ts,
					)
				]

		# Death cross: exit long
		if self._in_position and fast_now < slow_now and fast_prev >= slow_prev:
			pos = portfolio.positions.get(self.symbol)
			if pos and pos.quantity > 0:
				self._in_position = False
				return [
					MarketOrder(
						instrument=instrument,
						side=OrderSide.SELL,
						quantity=pos.quantity,
						timestamp=ts,
					)
				]

		return []


# -------------------------------- #
# --- RUN ------------------------ #
# -------------------------------- #


def main() -> None:
	symbol = "SYNTH"
	events = generate_ohlcv(symbol, periods=1500)

	# Buy-and-hold benchmark normalized to initial cash
	benchmark = pd.Series(
		[e.close for e in events],
		index=pd.DatetimeIndex([e.timestamp for e in events]),
	)
	benchmark = benchmark / benchmark.iloc[0] * 10_000.0

	portfolio = Portfolio(balances={Currency.USD: 10_000.0})
	broker = Broker(
		fill_policy=OHLCVFillPolicy(
			spread=FixedSpread(spread_pct=0.0005),
			slippage=FixedSlippage(slippage_pct=0.001),
		),
		commissions=[PercentageCommission(buy_pct=0.001, sell_pct=0.001)],
		portfolio=portfolio,
	)

	results = Backtest(
		strategy=MACrossover(symbol=symbol, fast=20, slow=50),
		portfolio=portfolio,
		broker=broker,
	).run(iter(events), benchmark=benchmark)

	print(results)
	print()

	summary = results.summary()
	col = max(len(k) for k in summary)
	for key, val in summary.items():
		if isinstance(val, float) and key not in ("elapsed_seconds",):
			print(f"  {key:<{col}}  {val:+.4f}")
		else:
			print(f"  {key:<{col}}  {val}")


if __name__ == "__main__":
	main()
