from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from pyquant.core.fill import Fill
from pyquant.core.order import (
	OrderSide,
	OrderType,
	StopLimitOrder,
	StopOrder,
	TrailingStopOrder,
)
from pyquant.event.event import OHLCV, MarketEvent, OrderBookSnapshot, Tick

if TYPE_CHECKING:
	from collections.abc import Callable

# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


class FillPolicy(ABC):
	"""Plugin boundary for order fill simulation. Subclass to define fill behavior."""

	@abstractmethod
	def fill(self, order, event: MarketEvent) -> list[Fill]: ...

	@staticmethod
	def _fill(order, price: float, ts) -> Fill:
		return Fill(
			order_id=order.order_id,
			instrument=order.instrument,
			side=order.side,
			quantity=order.quantity,
			price=price,
			timestamp=ts,
		)


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


class OHLCVFillPolicy(FillPolicy):
	"""OHLCV fill policy: market via spread/slippage, limit via bar-range crossing."""

	def __init__(self, spread, slippage):
		self.spread = spread
		self.slippage = slippage
		self._dispatch: dict[OrderType, Callable] = {
			OrderType.MARKET: self._fill_market,
			OrderType.LIMIT: self._fill_limit,
			OrderType.STOP: self._fill_stop,
			OrderType.STOP_LIMIT: self._fill_stop_limit,
			OrderType.TRAILING_STOP: self._fill_trailing_stop,
		}

	def fill(self, order, event: MarketEvent) -> list[Fill]:
		if not isinstance(event, OHLCV):
			return []
		handler = self._dispatch.get(order.order_type)
		return handler(order, event) if handler else []

	def _fill_market(self, order, event: OHLCV) -> list[Fill]:
		bid, ask = self.spread.get_bid_ask(event)
		price = self.slippage.apply(order, bid, ask, event)
		return [self._fill(order, price, event.timestamp)]

	def _fill_limit(self, order, event: OHLCV) -> list[Fill]:
		limit = order.limit_price
		if order.side == OrderSide.BUY:
			if event.low > limit:
				return []
			return [self._fill(order, min(limit, event.open), event.timestamp)]
		if event.high < limit:
			return []
		return [self._fill(order, max(limit, event.open), event.timestamp)]

	def _fill_stop(self, order: StopOrder, event: OHLCV) -> list[Fill]:
		s = order.stop_price
		if order.side == OrderSide.BUY:
			if event.high < s:
				return []
			return [self._fill(order, max(s, event.open), event.timestamp)]
		if event.low > s:
			return []
		return [self._fill(order, min(s, event.open), event.timestamp)]

	def _fill_stop_limit(self, order: StopLimitOrder, event: OHLCV) -> list[Fill]:
		if order.side == OrderSide.BUY:
			if event.high < order.stop_price:
				return []
			if event.low > order.limit_price:
				return []
			price = max(order.stop_price, event.open)
			if price > order.limit_price:
				return []
			return [self._fill(order, price, event.timestamp)]
		if event.low > order.stop_price:
			return []
		if event.high < order.limit_price:
			return []
		price = min(order.stop_price, event.open)
		if price < order.limit_price:
			return []
		return [self._fill(order, price, event.timestamp)]

	def _fill_trailing_stop(
		self, order: TrailingStopOrder, event: OHLCV
	) -> list[Fill]:
		if order.side == OrderSide.SELL:
			if order._peak_price is None:
				order._peak_price = event.high
				return []
			trail = order.compute_trail()
			stop = order._peak_price - trail
			triggered = event.low <= stop
			order._peak_price = max(order._peak_price, event.high)
			if triggered:
				return [self._fill(order, min(stop, event.open), event.timestamp)]
		else:
			if order._peak_price is None:
				order._peak_price = event.low
				return []
			trail = order.compute_trail()
			stop = order._peak_price + trail
			triggered = event.high >= stop
			order._peak_price = min(order._peak_price, event.low)
			if triggered:
				return [self._fill(order, max(stop, event.open), event.timestamp)]
		return []


class TickFillPolicy(FillPolicy):
	"""Tick fill policy: market via real bid/ask; limit checks bid/ask crossing."""

	def __init__(self, spread, slippage):
		self.spread = spread
		self.slippage = slippage
		self._dispatch: dict[OrderType, Callable] = {
			OrderType.MARKET: self._fill_market,
			OrderType.LIMIT: self._fill_limit,
			OrderType.STOP: self._fill_stop,
			OrderType.STOP_LIMIT: self._fill_stop_limit,
			OrderType.TRAILING_STOP: self._fill_trailing_stop,
		}

	def fill(self, order, event: MarketEvent) -> list[Fill]:
		if not isinstance(event, Tick):
			return []
		handler = self._dispatch.get(order.order_type)
		return handler(order, event) if handler else []

	def _fill_market(self, order, event: Tick) -> list[Fill]:
		bid, ask = self.spread.get_bid_ask(event)
		price = self.slippage.apply(order, bid, ask, event)
		return [self._fill(order, price, event.timestamp)]

	def _fill_limit(self, order, event: Tick) -> list[Fill]:
		limit = order.limit_price
		if order.side == OrderSide.BUY and event.ask <= limit:
			return [self._fill(order, min(limit, event.ask), event.timestamp)]
		if order.side == OrderSide.SELL and event.bid >= limit:
			return [self._fill(order, max(limit, event.bid), event.timestamp)]
		return []

	def _fill_stop(self, order: StopOrder, event: Tick) -> list[Fill]:
		if order.side == OrderSide.BUY and event.ask >= order.stop_price:
			return [self._fill(order, event.ask, event.timestamp)]
		if order.side == OrderSide.SELL and event.bid <= order.stop_price:
			return [self._fill(order, event.bid, event.timestamp)]
		return []

	def _fill_stop_limit(self, order: StopLimitOrder, event: Tick) -> list[Fill]:
		if order.side == OrderSide.BUY:
			if event.ask < order.stop_price or event.ask > order.limit_price:
				return []
			price = min(event.ask, order.limit_price)
			return [self._fill(order, price, event.timestamp)]
		if event.bid > order.stop_price or event.bid < order.limit_price:
			return []
		price = max(event.bid, order.limit_price)
		return [self._fill(order, price, event.timestamp)]

	def _fill_trailing_stop(
		self, order: TrailingStopOrder, event: Tick
	) -> list[Fill]:
		price = event.price
		if order.side == OrderSide.SELL:
			if order._peak_price is None:
				order._peak_price = price
				return []
			trail = order.compute_trail()
			triggered = event.bid <= order._peak_price - trail
			order._peak_price = max(order._peak_price, price)
			if triggered:
				return [self._fill(order, event.bid, event.timestamp)]
		else:
			if order._peak_price is None:
				order._peak_price = price
				return []
			trail = order.compute_trail()
			triggered = event.ask >= order._peak_price + trail
			order._peak_price = min(order._peak_price, price)
			if triggered:
				return [self._fill(order, event.ask, event.timestamp)]
		return []


class OrderBookFillPolicy(FillPolicy):
	"""Order book fill policy: market and limit orders use VWAP depth walking."""

	def __init__(self):
		self._dispatch: dict[OrderType, Callable] = {
			OrderType.MARKET: self._fill_market,
			OrderType.LIMIT: self._fill_limit,
			OrderType.STOP: self._fill_stop,
			OrderType.STOP_LIMIT: self._fill_stop_limit,
			OrderType.TRAILING_STOP: self._fill_trailing_stop,
		}

	def fill(self, order, event: MarketEvent) -> list[Fill]:
		if not isinstance(event, OrderBookSnapshot):
			return []
		handler = self._dispatch.get(order.order_type)
		return handler(order, event) if handler else []

	def _fill_market(self, order, event: OrderBookSnapshot) -> list[Fill]:
		levels = event.asks if order.side == OrderSide.BUY else event.bids
		vwap = self._walk_book(order.quantity, levels)
		return [self._fill(order, vwap, event.timestamp)]

	def _fill_limit(self, order, event: OrderBookSnapshot) -> list[Fill]:
		limit = order.limit_price
		if order.side == OrderSide.BUY:
			if not event.asks or event.asks[0][0] > limit:
				return []
			levels = [t for t in event.asks if t[0] <= limit]
		else:
			if not event.bids or event.bids[0][0] < limit:
				return []
			levels = [t for t in event.bids if t[0] >= limit]
		vwap = self._walk_book(order.quantity, levels)
		return [self._fill(order, vwap, event.timestamp)]

	def _fill_stop(self, order: StopOrder, event: OrderBookSnapshot) -> list[Fill]:
		mid = event.last_price
		if order.side == OrderSide.BUY and mid >= order.stop_price:
			vwap = self._walk_book(order.quantity, event.asks)
			return [self._fill(order, vwap, event.timestamp)]
		if order.side == OrderSide.SELL and mid <= order.stop_price:
			vwap = self._walk_book(order.quantity, event.bids)
			return [self._fill(order, vwap, event.timestamp)]
		return []

	def _fill_stop_limit(
		self, order: StopLimitOrder, event: OrderBookSnapshot
	) -> list[Fill]:
		mid = event.last_price
		if order.side == OrderSide.BUY:
			if mid < order.stop_price:
				return []
			levels = [t for t in event.asks if t[0] <= order.limit_price]
		else:
			if mid > order.stop_price:
				return []
			levels = [t for t in event.bids if t[0] >= order.limit_price]
		if not levels:
			return []
		vwap = self._walk_book(order.quantity, levels)
		return [self._fill(order, vwap, event.timestamp)]

	def _fill_trailing_stop(
		self, order: TrailingStopOrder, event: OrderBookSnapshot
	) -> list[Fill]:
		mid = event.last_price
		if order.side == OrderSide.SELL:
			if order._peak_price is None:
				order._peak_price = mid
				return []
			trail = order.compute_trail()
			triggered = mid <= order._peak_price - trail
			order._peak_price = max(order._peak_price, mid)
			if triggered:
				vwap = self._walk_book(order.quantity, event.bids)
				return [self._fill(order, vwap, event.timestamp)]
		else:
			if order._peak_price is None:
				order._peak_price = mid
				return []
			trail = order.compute_trail()
			triggered = mid >= order._peak_price + trail
			order._peak_price = min(order._peak_price, mid)
			if triggered:
				vwap = self._walk_book(order.quantity, event.asks)
				return [self._fill(order, vwap, event.timestamp)]
		return []

	@staticmethod
	def _walk_book(qty: float, levels: list[tuple[float, float]]) -> float:
		"""VWAP price for consuming `qty` units across order book levels."""
		remaining = qty
		total = 0.0
		for price, size in levels:
			fill = min(remaining, size)
			total += fill * price
			remaining -= fill
			if remaining <= 0:
				break
		if remaining > 0:
			total += remaining * levels[-1][0]
		return total / qty


class CompositeFillPolicy(FillPolicy):
	"""Tries each contained policy in order; returns the first non-empty fill list."""

	def __init__(self, *policies: FillPolicy):
		self.policies = policies

	def fill(self, order, event: MarketEvent) -> list[Fill]:
		for policy in self.policies:
			fills = policy.fill(order, event)
			if fills:
				return fills
		return []
