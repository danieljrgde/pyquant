from pyquant.broker.commission import Commission
from pyquant.broker.fill_policy import FillPolicy
from pyquant.core.bracket import BracketOrder
from pyquant.core.fill import Fill
from pyquant.core.order import (
	LimitOrder,
	Order,
	OrderStatus,
	StopLimitOrder,
	StopOrder,
	TimeInForce,
	TrailingStopOrder,
)
from pyquant.core.trade import Trade
from pyquant.event.event import OHLCV, MarketEvent, SplitEvent
from pyquant.portfolio.portfolio import Portfolio


class Broker:
	"""Manages order lifecycle: placement, settlement, expiry, and split adjustment."""

	def __init__(
		self,
		fill_policy: FillPolicy,
		commissions: list[Commission],
		portfolio: Portfolio,
	):
		# Config
		self.fill_policy = fill_policy
		self.commissions = commissions
		self.portfolio = portfolio

		# Records
		self.orders: list[Order] = []
		self.fills: list[Fill] = []

		# Internal state
		self._open_orders: list[Order] = []
		self._order_by_id: dict[str, Order] = {}
		self._brackets: dict[str, BracketOrder] = {}
		self._oco: dict[str, str] = {}

	# --- STRATEGY-FACING ------------ #

	def estimate_cost(self, order: Order, price: float) -> float:
		"""Check total commission before sizing."""
		return sum(c.calculate(order, price) for c in self.commissions)

	# --- ENGINE-FACING -------------- #

	def place_order(self, order: Order | BracketOrder) -> None:
		if isinstance(order, BracketOrder):
			order.entry.status = OrderStatus.OPEN
			self.orders.append(order.entry)
			self._open_orders.append(order.entry)
			self._order_by_id[order.entry.order_id] = order.entry
			self._brackets[order.entry.order_id] = order
			return
		order.status = OrderStatus.OPEN
		self.orders.append(order)
		self._open_orders.append(order)
		self._order_by_id[order.order_id] = order

	def settle(self, event: MarketEvent) -> None:
		sym = event.instrument.symbol
		for o in list(self._open_orders):
			if o.instrument.symbol != sym:
				continue

			# Expiry check
			self._maybe_expire(o, event)
			if o.status != OrderStatus.OPEN:
				continue

			# Get fills from policy
			fills = self.fill_policy.fill(o, event)

			# FOK: cancel if partial fill
			if (
				o.time_in_force == TimeInForce.FOK
				and fills
				and sum(f.quantity for f in fills) < o.quantity
			):
				o.status = OrderStatus.CANCELLED
				o.reject_reason = "FOK: partial fill"
				continue

			# Execute each fill
			for fill in fills:
				if o.status != OrderStatus.OPEN:
					break
				self._execute(o, fill)

			# IOC: cancel unfilled remainder
			if o.time_in_force == TimeInForce.IOC and o.status == OrderStatus.OPEN:
				o.status = OrderStatus.CANCELLED
				o.reject_reason = "IOC: partial fill"

		# Prune closed orders
		self._open_orders = [
			o for o in self._open_orders if o.status == OrderStatus.OPEN
		]

	def adjust_for_split(self, split: SplitEvent) -> None:
		for o in self._open_orders:
			if o.instrument.symbol != split.symbol:
				continue
			o.quantity *= split.ratio
			if isinstance(o, LimitOrder):
				o.limit_price /= split.ratio
			if isinstance(o, StopOrder):
				o.stop_price /= split.ratio
			if isinstance(o, StopLimitOrder):
				o.stop_price /= split.ratio
				o.limit_price /= split.ratio
			if isinstance(o, TrailingStopOrder) and o.trail_amount is not None:
				o.trail_amount /= split.ratio

	# --- INTERNAL ------------------- #

	def _maybe_expire(self, order: Order, event: MarketEvent) -> None:
		"""Cancel DAY orders spanning midnight and GTD orders past their expiry."""
		if (
			order.time_in_force == TimeInForce.DAY
			and isinstance(event, OHLCV)
			and order.timestamp.date() < event.timestamp.date()
		):
			order.status = OrderStatus.CANCELLED
			order.reject_reason = "expired (DAY)"
			return
		if (
			order.time_in_force == TimeInForce.GTD
			and order.expiry is not None
			and event.timestamp.date() > order.expiry
		):
			order.status = OrderStatus.CANCELLED
			order.reject_reason = "expired (GTD)"

	def _execute(self, order: Order, fill: Fill) -> None:
		# Affordability check
		commission = self.estimate_cost(order, fill.price)
		if not self.portfolio.can_afford(order, fill.price, commission):
			order.status = OrderStatus.REJECTED
			order.reject_reason = "insufficient buying power"
			return

		# Book trade and mark filled
		self.fills.append(fill)
		self.portfolio.book_trade(
			Trade(
				instrument=fill.instrument,
				side=fill.side,
				quantity=fill.quantity,
				price=fill.price,
				commission=commission,
				timestamp=fill.timestamp,
				order_id=fill.order_id,
			)
		)
		order.status = OrderStatus.FILLED
		self._on_filled(order)

	def _on_filled(self, order: Order) -> None:
		if order.order_id in self._brackets:
			bracket = self._brackets.pop(order.order_id)
			tp, sl = bracket.take_profit, bracket.stop_loss
			for leg in (tp, sl):
				leg.status = OrderStatus.OPEN
				self.orders.append(leg)
				self._open_orders.append(leg)
				self._order_by_id[leg.order_id] = leg
			self._oco[tp.order_id] = sl.order_id
			self._oco[sl.order_id] = tp.order_id
		if order.order_id in self._oco:
			cid = self._oco.pop(order.order_id)
			self._oco.pop(cid, None)
			counterpart = self._order_by_id.get(cid)
			if counterpart and counterpart.status == OrderStatus.OPEN:
				counterpart.status = OrderStatus.CANCELLED
				counterpart.reject_reason = "OCO: counterpart filled"
