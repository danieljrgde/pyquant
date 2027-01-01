"""What you ask for, and what you get: orders, their updates and their fills."""

import math
import uuid
from datetime import date
from enum import Enum, StrEnum
from typing import Self, TypedDict

from pydantic import ConfigDict, Field, model_validator

from pyquant.events import Event
from pyquant.market.instrument import Instrument
from pyquant.model import Model, Timestamp


class OrderSide(Enum):
	"""Whether an order or fill buys or sells."""

	BUY = "BUY"  #: more of it: opens or adds to a long, or closes a short
	SELL = "SELL"  #: less of it: closes a long, or opens or adds to a short

	@property
	def sign(self) -> int:
		"""How a fill moves the position: 1 for a buy and -1 for a sell."""
		return 1 if self is OrderSide.BUY else -1

	@property
	def opposite(self) -> OrderSide:
		"""The other side, which closes what this one opened."""
		return OrderSide.SELL if self is OrderSide.BUY else OrderSide.BUY


class OrderType(StrEnum):
	"""What traders call an order, given its prices.

	You never choose it. It follows from the prices you give, and `Order.order_type` tells
	you which one you got.
	"""

	MARKET = "market"  #: no prices; fills at once, at whatever price there is
	LIMIT = "limit"  #: with a `limit_price`; fills at that price or better
	STOP = "stop"  #: with a `stop_price`; becomes a market order once the price gets there
	STOP_LIMIT = "stop limit"  #: with both; becomes a limit order once the price gets there
	TRAILING_STOP = "trailing stop"  #: with a trail; its stop follows the best price


class TimeInForce(Enum):
	"""How long an order waits before it's cancelled.

	Example:
		>>> from pyquant import Bar, Strategy, TimeInForce
		>>> class MyStrategy(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         self.buy(bar.instrument, 10, limit_price=98, time_in_force=TimeInForce.DAY)
	"""

	GTC = "GTC"  #: good till cancelled, so it waits until it fills or you cancel it
	DAY = "DAY"  #: waits until the end of the day of the first event after you placed it
	IOC = "IOC"  #: immediate or cancel, so it takes what it can get at once, and cancels the rest
	FOK = "FOK"  #: fill or kill, so it fills completely at once, or not at all
	GTD = "GTD"  #: good till date, so it waits until the end of its `expiry` date


class OrderStatus(Enum):
	"""Where an order stands. The last three are final."""

	PENDING = "PENDING"  #: created, but not placed yet
	OPEN = "OPEN"  #: placed and waiting; part of it may already be filled
	FILLED = "FILLED"  #: filled completely
	REJECTED = "REJECTED"  #: refused before anything filled; `status_reason` says why
	CANCELLED = "CANCELLED"  #: stopped by you, the broker or its time in force; part may be filled


class OrderOptions(TypedDict, total=False):
	"""What you can add to an order. Without any of these, it's a market order.

	You don't create it yourself. Pass its fields to `Strategy.buy()` and `Strategy.sell()`.

	Example:
		>>> from pyquant import Bar, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         self.buy(bar.instrument, 10, limit_price=98, take_profit=110, stop_loss=95)
	"""

	limit_price: float | None  #: fill at this price or better
	stop_price: float | None  #: wait until the price gets here
	trail_amount: float | None  #: like stop_price, but follows the best price at this distance
	trail_pct: float | None  #: the same, as a fraction of the best price
	take_profit: float | None  #: once filled, close the position at this price or better
	stop_loss: float | None  #: once filled, close the position when the price gets here
	time_in_force: TimeInForce  #: how long it waits; until filled or cancelled by default
	expiry: date | None  #: last day of a GTD order


class Order(Model):
	"""An order to buy or sell. The prices you give decide how it fills.

	Without a price, it fills at market on the next event. With bars, that is the next
	open. A limit price sets the worst price you accept. With a stop price or a trail,
	the order waits until the market gets there.

	Take-profit and stop-loss make it a bracket: as the order fills, the broker places
	an order for each. When one of the two fills, it cancels the other.

	In a strategy, `self.buy()` and `self.sell()` create and place an order in one step.

	Raises:
		ValueError: If the prices don't go together, such as a take-profit below the
			stop-loss of a buy, or if a GTD order has no expiry.

	Example:
		>>> from pyquant import Order, OrderSide, Stock
		>>> order = Order(
		...     instrument=Stock(symbol="AAPL"), side=OrderSide.BUY, quantity=10, limit_price=98
		... )
		>>> print(order.order_type, order.status, order.remaining_quantity)
		limit OrderStatus.PENDING 10.0
	"""

	# Set by the strategy
	instrument: Instrument  #: what to trade
	side: OrderSide  #: whether to buy or to sell
	quantity: float = Field(gt=0)  #: how many shares, contracts, coins or lots; always positive
	limit_price: float | None = None  #: fill at this price or better
	stop_price: float | None = None  #: wait until the price gets here
	#: like `stop_price`, but follows the best price at this distance
	trail_amount: float | None = Field(default=None, gt=0)
	#: the same, as a fraction of the best price, so 0.05 is 5%
	trail_pct: float | None = Field(default=None, gt=0)
	take_profit: float | None = None  #: once filled, close the position at this price or better
	stop_loss: float | None = None  #: once filled, close the position when the price gets here
	time_in_force: TimeInForce = TimeInForce.GTC  #: how long it waits
	expiry: date | None = None  #: last day of a GTD order
	#: identifies it in fills and updates; made up if you don't give one
	order_id: str = Field(default_factory=lambda: str(uuid.uuid4()))

	# Updated by the broker and the exchange
	parent_id: str | None = None  #: the order whose position this one closes, in a bracket
	timestamp: Timestamp | None = None  #: when it was placed; None before the first event
	status: OrderStatus = OrderStatus.PENDING  #: where it stands
	status_reason: str | None = None  #: why it was rejected, cancelled or placed by the broker
	filled_quantity: float = 0.0  #: how much you got so far
	_active_day: date | None = None
	_best_price: float | None = None  # since a trailing stop was placed
	_is_triggered: bool = False
	_is_queued: bool = False
	_queue_ahead: float | None = None

	@model_validator(mode="after")
	def _check_combination(self) -> Self:
		if self.time_in_force == TimeInForce.GTD and self.expiry is None:
			raise ValueError("A GTD order needs an expiry date.")
		stops = [self.stop_price, self.trail_amount, self.trail_pct]
		if sum(stop is not None for stop in stops) > 1:
			raise ValueError("Give only one of stop_price, trail_amount and trail_pct.")
		if self.is_trailing and self.limit_price is not None:
			raise ValueError("A trailing stop fills at market, so it can't have a limit_price.")
		if (
			self.take_profit is not None
			and self.stop_loss is not None
			and self.side.sign * (self.take_profit - self.stop_loss) <= 0
		):
			raise ValueError(
				"take_profit must be above stop_loss for a buy order, and below it for a sell order."
			)
		return self

	@property
	def symbol(self) -> str:
		"""The symbol of its instrument."""
		return self.instrument.symbol

	@property
	def order_type(self) -> OrderType:
		"""What traders call it, given its prices: market, limit, stop and so on."""
		if self.is_trailing:
			return OrderType.TRAILING_STOP
		if self.stop_price is not None:
			return OrderType.STOP if self.limit_price is None else OrderType.STOP_LIMIT
		return OrderType.MARKET if self.limit_price is None else OrderType.LIMIT

	@property
	def is_trailing(self) -> bool:
		"""Whether its stop follows the market."""
		return self.trail_amount is not None or self.trail_pct is not None

	@property
	def is_waiting_for_stop(self) -> bool:
		"""Whether the market still has to reach its stop before it can fill."""
		return (self.stop_price is not None or self.is_trailing) and not self._is_triggered

	@property
	def is_queued(self) -> bool:
		"""Whether it waits in the order book for others to trade with it."""
		return self._is_queued

	@property
	def queue_ahead(self) -> float | None:
		"""Shares in line before a queued order at its price. None if that isn't known."""
		return self._queue_ahead

	@property
	def remaining_quantity(self) -> float:
		"""What still has to be filled."""
		return self.quantity - self.filled_quantity

	@classmethod
	def column_names(cls) -> list[str]:
		return ["type", *super().column_names()]

	def to_dict(self) -> dict[str, object]:
		return {"type": self.order_type.value, **super().to_dict()}

	# --- ENGINE-FACING ---

	def follow_price(self, best_price: float) -> float | None:
		"""Return the stop price in force, then let a trailing stop follow the market.

		A trailing stop goes by earlier prices only, so it has none on the first call.
		`best_price` is the latest high for a sell, or the latest low for a buy.
		"""
		if not self.is_trailing:
			return self.stop_price
		earlier_best = self._best_price
		if earlier_best is None:
			self._best_price = best_price
			return None
		is_sell = self.side == OrderSide.SELL
		self._best_price = (max if is_sell else min)(earlier_best, best_price)
		distance = self.trail_amount or earlier_best * (self.trail_pct or 0.0)
		return earlier_best - distance if is_sell else earlier_best + distance

	def trigger(self) -> None:
		"""Note that the market reached the stop. The order can fill from now on."""
		self._is_triggered = True

	def join_queue(self, *, shares_ahead: float | None) -> None:
		"""Wait in the order book, or update how many shares are in line before it."""
		self._is_queued = True
		self._queue_ahead = shares_ahead

	def record_fill(self, quantity: float) -> None:
		"""Count a fill, absorbing float error on the last partial one."""
		self.filled_quantity += quantity
		if self.filled_quantity >= self.quantity or math.isclose(
			self.filled_quantity, self.quantity
		):
			self.filled_quantity = self.quantity
			self.status = OrderStatus.FILLED

	def cancel(self, reason: str) -> None:
		self.status = OrderStatus.CANCELLED
		self.status_reason = reason

	def reject(self, reason: str) -> None:
		self.status = OrderStatus.REJECTED
		self.status_reason = reason

	def cancel_if_expired(self, today: date) -> None:
		"""Cancel a DAY order after its trading day, or a GTD order past its expiry.

		A DAY order is good for the day of the first event it meets, so an order
		placed on a daily bar's close can still fill on the next bar.
		"""
		if self.time_in_force == TimeInForce.DAY:
			if self._active_day is None:
				self._active_day = today
			elif today > self._active_day:
				self.cancel("expired (DAY)")
		elif (
			self.time_in_force == TimeInForce.GTD
			and self.expiry is not None
			and today > self.expiry
		):
			self.cancel("expired (GTD)")

	def adjust_for_split(self, ratio: float) -> None:
		"""Rescale to post-split shares: more shares, each at a lower price."""
		self.quantity *= ratio
		self.filled_quantity *= ratio
		self.limit_price = _divide(self.limit_price, ratio)
		self.stop_price = _divide(self.stop_price, ratio)
		self.trail_amount = _divide(self.trail_amount, ratio)
		self.take_profit = _divide(self.take_profit, ratio)
		self.stop_loss = _divide(self.stop_loss, ratio)
		self._best_price = _divide(self._best_price, ratio)
		self._queue_ahead = None  # until the new book shows it


class OrderUpdate(Event):
	"""How an order stands after a fill, a rejection or a cancellation.

	The broker creates it, and the strategy gets it in `on_order_update()`.

	Example:
		This strategy prints every order that failed:

		>>> from pyquant import OrderStatus, OrderUpdate, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_order_update(self, update: OrderUpdate) -> None:
		...         if update.status == OrderStatus.REJECTED:
		...             print(update.timestamp, update.instrument.symbol, update.reason)
	"""

	model_config = ConfigDict(frozen=True)

	order_id: str  #: the order this is about
	parent_id: str | None = None  #: the order whose position it closes, in a bracket
	instrument: Instrument  #: what the order trades
	status: OrderStatus  #: where the order stands now
	filled_quantity: float  #: how much was filled so far
	remaining_quantity: float  #: how much wasn't
	reason: str | None  #: why it was rejected or cancelled, or why the broker placed it


class Fill(Event):
	"""All or part of an order, executed at one price.

	A fill model creates it, and the broker adds the commission. The strategy gets it in
	`on_fill()`, and all of them are in `broker.fills` and `results.fills`.

	Example:
		This strategy protects each purchase with a trailing stop:

		>>> from pyquant import Fill, OrderSide, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_fill(self, fill: Fill) -> None:
		...         if fill.side == OrderSide.BUY:
		...             self.sell(fill.instrument, fill.quantity, trail_pct=0.08)
	"""

	model_config = ConfigDict(frozen=True)

	instrument: Instrument  #: what was traded
	side: OrderSide  #: whether you bought or sold
	quantity: float = Field(gt=0)  #: how much was filled; always positive
	price: float  #: what you paid or got per unit, with spread and slippage
	commission: float = 0.0  #: in the currency of the instrument
	order_id: str  #: the order it belongs to


def _divide(price: float | None, ratio: float) -> float | None:
	return None if price is None else price / ratio
