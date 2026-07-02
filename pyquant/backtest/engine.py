import time
from collections.abc import Iterable
from itertools import groupby

import pandas as pd

from pyquant.backtest.results import BacktestResults
from pyquant.broker.broker import Broker
from pyquant.event.event import (
	DividendEvent,
	Event,
	FXEvent,
	MarketEvent,
	SessionChangeEvent,
	SplitEvent,
)
from pyquant.portfolio.portfolio import Portfolio
from pyquant.strategy.strategy import Strategy


class Backtest:
	"""Runs a strategy against an event stream and collects the results."""

	def __init__(self, strategy: Strategy, portfolio: Portfolio, broker: Broker):
		self.strategy = strategy
		self.portfolio = portfolio
		self.broker = broker

	def run(
		self,
		stream: Iterable[Event],
		benchmark: pd.Series | None = None,
	) -> BacktestResults:
		"""Run the event loop and return results.

		stream must be ascending by timestamp.
		"""
		t0 = time.perf_counter()
		_sessions: dict = {}
		self.strategy.on_start()

		for ts, group in groupby(stream, key=lambda e: e.timestamp):
			market_events: dict[str, MarketEvent] = {}

			# Process events and collect market data
			for e in group:
				self.strategy.on_event(e)
				if isinstance(e, SplitEvent):
					self.portfolio.handle_split(e)
					self.broker.adjust_for_split(e)
				elif isinstance(e, DividendEvent):
					self.portfolio.handle_dividend(e)
				elif isinstance(e, SessionChangeEvent):
					_sessions[e.symbol] = e.session
				elif isinstance(e, FXEvent):
					if e.quote == self.portfolio.base_currency:
						self.portfolio.update_fx_rate(e.base, e.rate)
				elif isinstance(e, MarketEvent):
					market_events[e.instrument.symbol] = e

			# Settle open orders against split-adjusted prices
			for sym, e in market_events.items():
				self.broker.settle(e)
				self.portfolio.update_price(sym, e.last_price)

			# Filter to tradeable symbols and dispatch to strategy
			# symbols with no session info are always included (treat as tradeable)
			tradeable = {
				s: ev
				for s, ev in market_events.items()
				if s not in _sessions
				or _sessions[s] in self.strategy.tradeable_sessions
			}
			orders = self.strategy.on_timestamp(
				ts, tradeable, self.portfolio, self.broker, dict(_sessions)
			)
			for order in orders:
				self.broker.place_order(order)

			# Record equity snapshot
			if market_events:
				self.portfolio.record_equity(ts)

		self.strategy.on_end()
		elapsed = time.perf_counter() - t0

		idx, vals = zip(*self.portfolio.equity_curve, strict=False)
		equity = pd.Series(vals, index=pd.DatetimeIndex(idx))
		return BacktestResults(
			equity,
			self.portfolio.closed_pnls,
			self.broker.orders,
			self.portfolio.trades,
			self.broker.fills,
			benchmark=benchmark,
			elapsed_seconds=elapsed,
		)
