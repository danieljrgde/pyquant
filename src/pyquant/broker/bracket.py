from pyquant.market.prices import Bar, MarketEvent
from pyquant.orders import Fill, Order, OrderStatus, OrderType


class Bracket:
	"""An order with a take-profit, a stop-loss or both, and the exits that close it.

	The exits are created on the first fill of the entry, and always match the
	quantity held.
	"""

	def __init__(self, entry: Order) -> None:
		self.entry = entry
		self.exits: list[Order] = []  # stop first: assume the worst if one bar hits both

	def on_entry_fill(self) -> list[Order]:
		"""Resize the exits. Returns those to open, which is only on the first fill."""
		held = self.entry.filled_quantity
		if self.exits:
			for leg in self.exits:
				leg.quantity = held
			return []
		if self.entry.stop_loss is not None:
			self.exits.append(self._build_exit(stop_price=self.entry.stop_loss))
		if self.entry.take_profit is not None:
			self.exits.append(self._build_exit(limit_price=self.entry.take_profit))
		return self.exits

	def on_exit_fill(self, order: Order, fill: Fill) -> list[Order]:
		"""Stop entering and shrink or cancel the other exit. Returns cancelled orders."""
		cancelled = []
		if self.entry.status == OrderStatus.OPEN:
			self.entry.cancel("bracket exit filled")
			cancelled.append(self.entry)

		for other in self.exits:
			if other is order or other.status != OrderStatus.OPEN:
				continue
			is_done = order.status == OrderStatus.FILLED
			if not is_done:
				other.quantity = max(other.quantity - fill.quantity, other.filled_quantity)
			if is_done or other.remaining_quantity <= 0:
				other.cancel("OCO: counterpart filled")
				cancelled.append(other)
		return cancelled

	def same_bar_exits(
		self, event: MarketEvent, entry_fill: Fill
	) -> list[tuple[Order, MarketEvent]]:
		"""Exits that the rest of the entry's own bar can still hit, with that rest.

		A market entry fills at the open, so the whole bar is ahead of it. Other
		entries fill at an unknown point, so only the stop is checked: the
		pessimistic reading. The bar then starts at the entry price, because its
		real open may have come before the entry.
		"""
		if not isinstance(event, Bar):
			return []
		if self.entry.order_type == OrderType.MARKET:
			return [(leg, event) for leg in self.exits]
		rest = event.model_copy(update={"open": entry_fill.price})
		return [(leg, rest) for leg in self.exits if leg.stop_price is not None]

	def _build_exit(
		self, *, limit_price: float | None = None, stop_price: float | None = None
	) -> Order:
		return Order(
			instrument=self.entry.instrument,
			side=self.entry.side.opposite,
			quantity=self.entry.filled_quantity,
			limit_price=limit_price,
			stop_price=stop_price,
			parent_id=self.entry.order_id,
		)
