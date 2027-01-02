import logging
import time
from collections import Counter
from collections.abc import Iterable
from itertools import groupby

import pandas as pd

from pyquant.broker.broker import Broker
from pyquant.events import Event
from pyquant.market.prices import MarketEvent
from pyquant.performance.metrics import TRADING_DAYS_PER_YEAR
from pyquant.performance.results import BacktestResults
from pyquant.strategy import Strategy
from pyquant.stream import replay_rank

logger = logging.getLogger(__name__)


class Backtest:
	"""Runs a strategy on past data, one event at a time.

	For each event, the broker goes first: it updates prices and fills open orders. Then
	the strategy sees the event and can place new orders, for later events to fill.

	Args:
		strategy: What decides when to trade.
		broker: The account it trades with. Use a new one for each run.

	Example:
		>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy
		>>> from sample_data import make_prices  # made-up prices, from the examples folder
		>>> class BuyAndHold(Strategy):
		...     def on_bar(self, bar):
		...         if not self.broker.orders:
		...             self.buy(bar.instrument, 50)
		>>> aapl = Stock(symbol="AAPL")
		>>> stream = EventStream()
		>>> for row in make_prices().itertuples():
		...     stream.add(
		...         Bar(
		...             instrument=aapl,
		...             timestamp=row.Index,
		...             open=row.open,
		...             high=row.high,
		...             low=row.low,
		...             close=row.close,
		...             volume=row.volume,
		...         )
		...     )
		>>> results = Backtest(BuyAndHold(), Broker(cash=10_000)).run(stream)
		>>> results
		BacktestResults(total_return=20.98%, sharpe_ratio=0.55, max_drawdown=-22.69%, closed_trades=0)
	"""

	def __init__(self, strategy: Strategy, broker: Broker) -> None:
		self.strategy = strategy  #: the strategy to run
		self.broker = broker  #: the account it trades with

	def run(
		self,
		stream: Iterable[Event],
		benchmark: pd.Series | None = None,
		*,
		periods_per_year: int = TRADING_DAYS_PER_YEAR,
		risk_free_rate: float = 0.0,
	) -> BacktestResults:
		"""Send every event through the broker and the strategy, and sum up how it went.

		Args:
			stream: The events to go through, usually an `EventStream`. A list of bars works
				too. So does a generator that reads a large file piece by piece, as long as its
				events are in time order.
			benchmark: Prices to compare with, indexed by date. Without them, results have no
				alpha, beta and the like.
			periods_per_year: Trading days in a year: 252 for stocks, 365 for markets that
				never close. For slower data, count its periods, such as 52 for weekly bars.
			risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.

		Returns:
			Everything that happened, with metrics and plots.

		Raises:
			ValueError: If the stream isn't in time order or has no market events, or if
				the broker was already used.
		"""
		if self.broker.now is not None:
			raise ValueError(
				"This broker was already used, so its account isn't at the start anymore. "
				"Create a new Broker for each run."
			)
		portfolio = self.broker.portfolio
		t0 = time.perf_counter()
		self.strategy.connect(self.broker)
		self.strategy.on_start()

		previous: pd.Timestamp | None = None
		for ts, group in groupby(stream, key=lambda e: e.timestamp):
			if previous is not None and ts < previous:
				raise ValueError(
					f"Events must be in time order, but {ts} came after {previous}. "
					"Add them to an EventStream, which sorts them."
				)
			previous = ts
			events = sorted(group, key=replay_rank)
			for event in events:
				self._process(event)
			self.broker.finish_cancelling()
			if any(isinstance(event, MarketEvent) for event in events):
				self.broker.settle()
			self._report_updates()  # orders cancelled by the strategy or a margin call

		self.broker.close_last_day()
		self._report_updates()
		self.strategy.on_end()
		self.broker.finish_cancelling()
		if not portfolio.equity_curve:
			raise ValueError(
				"The stream has no market events, so there are no results. "
				"If it's a generator, check that it wasn't already used up."
			)
		elapsed = time.perf_counter() - t0
		statuses = Counter(order.status.value for order in self.broker.orders)
		logger.debug(
			"Backtest finished: seconds=%.2f fills=%d orders=%s",
			elapsed,
			len(self.broker.fills),
			dict(statuses),
		)

		idx, vals = zip(*portfolio.equity_curve, strict=False)
		equity = pd.Series(vals, index=pd.DatetimeIndex(idx))
		return BacktestResults(
			equity,
			portfolio.closed_trades,
			self.broker.orders,
			self.broker.fills,
			realized_pnl=portfolio.realized_pnl,
			benchmark=benchmark,
			periods_per_year=periods_per_year,
			risk_free_rate=risk_free_rate,
			elapsed_seconds=elapsed,
		)

	def _process(self, event: Event) -> None:
		"""Let the broker take in an event, then show the strategy what happened."""
		self.broker.process(event)
		self._report_updates()
		if self._is_visible(event):
			self.strategy.dispatch(event)
			self._report_updates()  # orders just cancelled or rejected

	def _is_visible(self, event: Event) -> bool:
		"""Whether the strategy may see an event, given the symbol's trading session."""
		if not isinstance(event, MarketEvent):
			return True
		session = self.broker.market.sessions.get(event.symbol)
		return session is None or session in self.strategy.tradeable_sessions

	def _report_updates(self) -> None:
		# What the strategy does here is reported next time. A strategy that answers every
		# rejection with a new order would otherwise never get past this event.
		for update in self.broker.collect_updates():
			self.strategy.dispatch(update)
