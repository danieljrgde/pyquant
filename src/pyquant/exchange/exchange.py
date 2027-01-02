import logging
import math
from collections.abc import Iterator

from pandas import Timestamp

from pyquant.events import Split
from pyquant.exchange.fill_models import FillModel
from pyquant.market.market import Market
from pyquant.market.prices import Bar, MarketEvent
from pyquant.orders import Fill, Order, OrderStatus, TimeInForce

logger = logging.getLogger(__name__)


class Exchange:
	"""Simulated exchange: holds the open orders.

	It fills them on market events, and knows nothing about cash or commission. That is
	the broker's job.
	"""

	def __init__(self, fill_model: FillModel) -> None:
		self.fill_model = fill_model
		self.market = Market()
		self._open_orders: dict[str, list[Order]] = {}  # by symbol
		self._warned: set[type[MarketEvent]] = set()

	def add_order(self, order: Order) -> None:
		"""Open an order. It can fill on events later than its timestamp."""
		order.status = OrderStatus.OPEN
		self._open_orders[order.symbol] = [
			*self.open_orders(order.symbol),
			order,
		]  # drops closed orders

	def open_orders(self, symbol: str | None = None) -> list[Order]:
		"""Orders still open for a symbol, oldest first, or for all symbols."""
		if symbol is None:
			return [order for known in self._open_orders for order in self.open_orders(known)]
		return [o for o in self._open_orders.get(symbol, []) if o.status == OrderStatus.OPEN]

	def fillable_orders(self, event: MarketEvent) -> list[tuple[Order, MarketEvent]]:
		"""Open orders an event can fill, oldest first, each with the part that is after it.

		An event with the same timestamp as the order may describe a time before it, as
		the open of a bar does.
		"""
		return [
			(order, self._part_after(order, event))
			for order in self.open_orders(event.symbol)
			if order.timestamp is None or order.timestamp < event.timestamp
		]

	def fill_order(self, order: Order, event: MarketEvent) -> Iterator[Fill]:
		"""Yield the fills an open order gets from an event.

		Record each fill on the order before asking for the next. Then the order's time
		in force is applied: it is cancelled if it has expired, if it is fill-or-kill
		and can't fill completely, or if it is immediate-or-cancel and has a rest. Events
		that give it no chance to fill don't count, nor do those before its stop is reached.
		"""
		order.cancel_if_expired(event.timestamp.date())
		if order.status != OrderStatus.OPEN:
			return
		if not self.fill_model.supports(event, self.market):
			self._warn_unsupported(event)
		fills = self.fill_model.find_fills(order, event, self.market)
		if fills is None or (not fills and order.is_waiting_for_stop):
			return

		if order.time_in_force == TimeInForce.FOK:
			available = sum(f.quantity for f in fills)
			if available < order.quantity and not math.isclose(available, order.quantity):
				order.cancel("FOK: not fully fillable")
				return

		for fill in fills:
			yield fill
			self.fill_model.after_fill(fill, event, self.market)
		self._cancel_ioc_rest(order)

	def adjust_for_split(self, split: Split) -> None:
		for order in self.open_orders(split.symbol):
			order.adjust_for_split(split.ratio)

	def _part_after(self, order: Order, event: MarketEvent) -> MarketEvent:
		"""Return what an order can fill on, without prices from before it was placed.

		A bar that was already running then is reduced to its close, the only price that
		is surely later. A bar starts when the previous one ends, as far as anyone can tell.
		"""
		if order.timestamp is None or not isinstance(event, Bar):
			return event
		started = self.market.previous_bar_times.get(event.symbol)
		if _is_midnight(event.timestamp) and (started is None or _is_midnight(started)):
			return event  # stamped with its date, so the order is from an earlier day
		if started is not None and order.timestamp <= started:
			return event
		return event.model_copy(
			update={"open": event.close, "high": event.close, "low": event.close}
		)

	def _cancel_ioc_rest(self, order: Order) -> None:
		if order.time_in_force == TimeInForce.IOC and order.status == OrderStatus.OPEN:
			order.cancel("IOC: partial fill" if order.filled_quantity else "IOC: no fill")

	def _warn_unsupported(self, event: MarketEvent) -> None:
		"""Say once per kind of data that orders can't fill on it."""
		if type(event) in self._warned:
			return
		self._warned.add(type(event))
		logger.warning(
			"Orders can't fill on this data: event_type=%s fill_model=%s",
			type(event).__name__,
			type(self.fill_model).__name__,
		)


def _is_midnight(time: Timestamp) -> bool:
	return time == time.normalize()
