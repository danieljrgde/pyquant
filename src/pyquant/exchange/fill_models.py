import logging
import math
from abc import ABC, abstractmethod
from collections.abc import Iterable
from itertools import takewhile
from typing import NamedTuple

from pandas import Timestamp

from pyquant.exchange.costs import Slippage, Spread
from pyquant.market.market import DataDetail, Market
from pyquant.market.order_book import BookLevel, BookSnapshot, BookUpdate, OrderBook
from pyquant.market.prices import Bar, MarketEvent, Quote, Trade
from pyquant.orders import Fill, Order, OrderSide

logger = logging.getLogger(__name__)

DEFAULT_VOLUME_LIMIT = 0.1


class FillModel(ABC):
	"""Decides when orders fill, at what price and how much. Subclass it for your own rules.

	By default, a broker chooses a model by the most detailed data of each symbol. With
	`Broker(fill_model=...)`, you choose yourself. A model doesn't check whether you can pay:
	the broker does that.

	Example:
		Market orders fill at the close of the next bar, instead of its open:

		>>> from pyquant import Bar, BarFillModel, Broker, FixedSlippage, FixedSpread, OrderType
		>>> class FillAtClose(BarFillModel):
		...     def find_fills(self, order, event, market):
		...         if isinstance(event, Bar) and order.order_type == OrderType.MARKET:
		...             event = event.model_copy(update={"open": event.close})
		...         return super().find_fills(order, event, market)
		>>> broker = Broker(cash=10_000, fill_model=FillAtClose(FixedSpread(), FixedSlippage()))
	"""

	@abstractmethod
	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		"""Return the fills an order gets from an event.

		Args:
			order: An open order for the symbol of the event.
			event: A bar, trade, quote or change of the order book.
			market: The state of the market. It already includes the event.

		Returns:
			The fills, or an empty list if the price wasn't reached. None means that the event
			gives the order no chance at all, so an immediate-or-cancel order keeps waiting for
			one that does.
		"""

	# Empty on purpose, not abstract: only models that track used shares need it
	def after_fill(self, fill: Fill, event: MarketEvent, market: Market) -> None:  # noqa: B027
		"""Called when a fill from this event was recorded, before the next order's turn.

		Use it to remember what was taken, so that the next order can't get it too.

		Args:
			fill: What was filled.
			event: The event it filled on.
			market: The state of the market.
		"""

	def supports(self, event: MarketEvent, market: Market) -> bool:
		"""Return whether orders could ever fill on this kind of data.

		Args:
			event: The event to check.
			market: The state of the market.

		Returns:
			True by default. With False, the event is skipped.
		"""
		return True


class AutomaticFillModel(FillModel):
	"""Fills on the most detailed data that a symbol has had. The broker's default.

	That is the order book or quotes, then trades, then bars. Less detailed data can't
	fill orders too, because it would ignore the shares that the other shows.

	You get it with every `Broker`, unless you give one a `fill_model`.

	Args:
		spread: Estimates bid and ask, for bars and trades.
		slippage: How much worse than bid and ask orders fill, for bars and trades.
		volume_limit: The share of the volume that your orders can get. None is no limit.
	"""

	def __init__(
		self,
		spread: Spread,
		slippage: Slippage,
		*,
		volume_limit: float | None = DEFAULT_VOLUME_LIMIT,
	) -> None:
		self._models: dict[DataDetail, FillModel] = {
			DataDetail.BARS: BarFillModel(spread, slippage, volume_limit=volume_limit),
			DataDetail.TRADES: TradeFillModel(spread, slippage, volume_limit=volume_limit),
			DataDetail.BOOK: OrderBookFillModel(),
		}

	def supports(self, event: MarketEvent, market: Market) -> bool:
		return event.symbol in market.detail

	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		if event.symbol not in market.detail:
			return None
		return self._models[market.detail[event.symbol]].find_fills(order, event, market)

	def after_fill(self, fill: Fill, event: MarketEvent, market: Market) -> None:
		self._models[market.detail[event.symbol]].after_fill(fill, event, market)


class PriceRange(NamedTuple):
	"""Where the price went during an event. All three are equal if it's one moment."""

	open: float
	low: float
	high: float


class OrderTypeFillModel[D](FillModel):
	"""Handles stops and limits the same way for every kind of data."""

	event_types: tuple[type[MarketEvent], ...]

	def supports(self, event: MarketEvent, market: Market) -> bool:
		return isinstance(event, self.event_types)

	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		data = self._read(event, market)
		if data is None:
			return None
		if not order.is_waiting_for_stop:
			return self._fill_live(order, data)
		prices = self._price_range(data)
		stop_fill_price = None if prices is None else _cross_stop(order, prices)
		if stop_fill_price is None:
			return []
		order.trigger()
		return self._fill_triggered(order, data, stop_fill_price)

	@abstractmethod
	def _read(self, event: MarketEvent, market: Market) -> D | None:
		"""Return the data to fill against, or None if this event has none."""

	@abstractmethod
	def _price_range(self, data: D, /) -> PriceRange | None:
		"""Where the price went, to check stops. None if there is no price."""

	@abstractmethod
	def _fill_market(self, order: Order, data: D, /) -> list[Fill]: ...

	@abstractmethod
	def _fill_limit(self, order: Order, limit: float, data: D, /) -> list[Fill]: ...

	def _fill_live(self, order: Order, data: D) -> list[Fill]:
		if order.limit_price is None:
			return self._fill_market(order, data)
		return self._fill_limit(order, order.limit_price, data)

	def _fill_triggered(self, order: Order, data: D, price: float, /) -> list[Fill]:
		"""Fill an order whose stop was just reached at `price`."""
		return self._fill_live(order, data)


class Tradable[E: Bar | Trade](NamedTuple):
	"""A bar or trade, and how much of its volume your orders can still get."""

	event: E
	quantity_left: float


class VolumeFillModel[E: Bar | Trade](OrderTypeFillModel[Tradable[E]]):
	"""Shared by data that shows what others traded, but not what was on offer.

	All your orders together get at most `volume_limit` of the volume, and the rest waits
	for the next event. Bid and ask are estimated.
	"""

	def __init__(
		self,
		spread: Spread,
		slippage: Slippage,
		*,
		volume_limit: float | None = DEFAULT_VOLUME_LIMIT,
	) -> None:
		if volume_limit is not None and not 0 < volume_limit <= 1:
			raise ValueError("volume_limit must be above 0 and at most 1, or None for no limit.")
		self.spread = spread
		self.slippage = slippage
		self.volume_limit = volume_limit

	def after_fill(self, fill: Fill, event: MarketEvent, market: Market) -> None:
		market.volume_used[event.symbol] += fill.quantity

	def _limit_volume(self, event: E, volume: float, market: Market) -> Tradable[E]:
		if self.volume_limit is None:
			return Tradable(event, math.inf)
		allowed = volume * self.volume_limit
		used = market.volume_used[event.symbol]
		return Tradable(event, 0.0 if math.isclose(used, allowed) else allowed - used)

	def _fill_with_costs(self, order: Order, data: Tradable[E], priced: E) -> list[Fill]:
		"""Fill around the last price of `priced`, with spread and slippage."""
		bid, ask = self.spread.get_bid_ask(priced)
		quantity = min(order.remaining_quantity, data.quantity_left)
		part = order.model_copy(update={"quantity": quantity})  # only this moves the price
		return self._fill_what_is_left(order, data, self.slippage.apply(part, bid, ask, priced))

	def _fill_what_is_left(self, order: Order, data: Tradable[E], price: float) -> list[Fill]:
		quantity = min(order.remaining_quantity, data.quantity_left)
		if quantity <= 0:
			return []
		return [_build_fill(order, price, data.event.timestamp, quantity=quantity)]


class BarFillModel(VolumeFillModel[Bar]):
	"""Fills on bars: market orders at the open, others when the bar reaches their price.

	An order placed while a bar was already running can only fill at the close of that bar.

	Market and stop orders pay spread and slippage. Limit orders never do, because they
	fill at their limit or better. If an order is larger than the volume limit allows, the
	rest waits for the next bar.

	Args:
		spread: Estimates bid and ask.
		slippage: How much worse than bid and ask orders fill.
		volume_limit: The share of the volume of each bar that your orders can get. None is
			no limit.

	Raises:
		ValueError: If `volume_limit` isn't above 0 and at most 1.

	Example:
		>>> from pyquant import BarFillModel, Broker, FixedSlippage, FixedSpread
		>>> model = BarFillModel(FixedSpread(0.001), FixedSlippage(0.002), volume_limit=0.02)
		>>> broker = Broker(cash=10_000, fill_model=model)
	"""

	event_types = (Bar,)

	def __init__(
		self,
		spread: Spread,
		slippage: Slippage,
		*,
		volume_limit: float | None = DEFAULT_VOLUME_LIMIT,
	) -> None:
		super().__init__(spread, slippage, volume_limit=volume_limit)
		self._warned: set[str] = set()  # symbols

	def _read(self, event: MarketEvent, market: Market) -> Tradable[Bar] | None:
		if not isinstance(event, Bar):
			return None
		if self.volume_limit is not None and event.volume == 0:
			self._warn_no_volume(event)
		return self._limit_volume(event, event.volume, market)

	def _price_range(self, data: Tradable[Bar]) -> PriceRange:
		return PriceRange(data.event.open, data.event.low, data.event.high)

	def _fill_market(self, order: Order, data: Tradable[Bar]) -> list[Fill]:
		return self._fill_inside_bar(order, data, data.event.open)

	def _fill_limit(self, order: Order, limit: float, data: Tradable[Bar]) -> list[Fill]:
		bar = data.event
		if order.side == OrderSide.BUY:
			reached, price = bar.low <= limit, min(limit, bar.open)
		else:
			reached, price = bar.high >= limit, max(limit, bar.open)
		return self._fill_what_is_left(order, data, price) if reached else []

	def _fill_triggered(self, order: Order, data: Tradable[Bar], price: float) -> list[Fill]:
		if order.limit_price is None:
			return self._fill_inside_bar(order, data, price)
		# If the price is already past the limit, the order rests until a later bar:
		# the path within a bar is unknown.
		if not _is_within_limit(order.side, order.limit_price, price):
			return []
		return self._fill_what_is_left(order, data, price)

	def _fill_inside_bar(self, order: Order, data: Tradable[Bar], price: float) -> list[Fill]:
		"""Fill as if the bar had just reached a price, because costs use the last one."""
		return self._fill_with_costs(order, data, data.event.model_copy(update={"close": price}))

	def _warn_no_volume(self, bar: Bar) -> None:
		"""Say once per symbol that an order had to wait, in case the data has no volumes."""
		if bar.symbol in self._warned:
			return
		self._warned.add(bar.symbol)
		logger.warning(
			"No fill on a bar without volume. If your data has no volumes, use "
			"volume_limit=None: symbol=%s time=%s",
			bar.symbol,
			bar.timestamp,
		)


class TradeFillModel(VolumeFillModel[Trade]):
	"""Fills on trades, for data without quotes, around the price of each trade.

	Args:
		spread: Estimates bid and ask around the price of a trade.
		slippage: How much worse than bid and ask orders fill.
		volume_limit: The share of the size of each trade that your orders can get. None is
			no limit.

	Raises:
		ValueError: If `volume_limit` isn't above 0 and at most 1.

	Example:
		>>> from pyquant import Broker, FixedSlippage, FixedSpread, TradeFillModel
		>>> model = TradeFillModel(FixedSpread(0.001), FixedSlippage(0.0), volume_limit=0.5)
		>>> broker = Broker(cash=10_000, fill_model=model)
	"""

	event_types = (Trade,)

	def _read(self, event: MarketEvent, market: Market) -> Tradable[Trade] | None:
		if not isinstance(event, Trade):
			return None
		return self._limit_volume(event, event.size, market)

	def _price_range(self, data: Tradable[Trade]) -> PriceRange:
		return PriceRange(data.event.price, data.event.price, data.event.price)

	def _fill_market(self, order: Order, data: Tradable[Trade]) -> list[Fill]:
		return self._fill_with_costs(order, data, data.event)

	def _fill_limit(self, order: Order, limit: float, data: Tradable[Trade]) -> list[Fill]:
		bid, ask = self.spread.get_bid_ask(data.event)
		price = ask if order.side == OrderSide.BUY else bid
		if not _is_within_limit(order.side, limit, price):
			return []
		return self._fill_what_is_left(order, data, price)


class OrderBookFillModel(OrderTypeFillModel[OrderBook]):
	"""Fills on quotes or an order book, and never more than they show.

	Shares that your orders took stay used until the data shows another size there.
	A limit order first takes what it can. The rest waits at its price, behind the
	shares already there, and fills when others trade through that line.

	Example:
		>>> from pyquant import Broker, OrderBookFillModel
		>>> broker = Broker(cash=10_000, fill_model=OrderBookFillModel())
	"""

	event_types = (Quote, BookSnapshot, BookUpdate)

	def supports(self, event: MarketEvent, market: Market) -> bool:
		if isinstance(event, Trade):  # it only moves the line, so there must be a book
			return market.find_book(event.symbol) is not None
		return super().supports(event, market)

	def find_fills(self, order: Order, event: MarketEvent, market: Market) -> list[Fill] | None:
		if isinstance(event, Trade):
			book = market.find_book(event.symbol)
			return None if book is None else self._fill_from_trade(order, event, book)
		return super().find_fills(order, event, market)

	def after_fill(self, fill: Fill, event: MarketEvent, market: Market) -> None:
		if isinstance(event, Trade):
			book = market.find_book(event.symbol)
			if book is not None:
				book.use_trade(fill.quantity)
		elif book := self._read(event, market):
			book.use_shares(fill.side, fill.quantity)

	def _read(self, event: MarketEvent, market: Market) -> OrderBook | None:
		if not isinstance(event, self.event_types):
			return None
		if isinstance(event, Quote) and event.symbol in market.books:
			return None  # the book already says more than a quote
		return market.find_book(event.symbol)

	def _price_range(self, book: OrderBook) -> PriceRange | None:
		mid = book.mid_price
		return None if mid is None else PriceRange(mid, mid, mid)

	def _fill_market(self, order: Order, book: OrderBook) -> list[Fill]:
		return self._walk_book(order, book.available(order.side), book.timestamp)

	def _fill_limit(self, order: Order, limit: float, book: OrderBook) -> list[Fill]:
		reachable = takewhile(
			lambda level: _is_within_limit(order.side, limit, level.price),
			book.available(order.side),
		)
		ahead = book.size_ahead(order.side, limit)
		if not order.is_queued:
			order.join_queue(shares_ahead=ahead)
			return self._walk_book(order, reachable, book.timestamp)

		# Others left the line, or the data now shows it. New ones join behind the order.
		if order.queue_ahead is None:
			order.join_queue(shares_ahead=ahead)
		elif ahead is not None:
			order.join_queue(shares_ahead=min(order.queue_ahead, ahead))
		quantity = min(order.remaining_quantity, sum(level.size for level in reachable))
		return self._fill_queued(order, limit, quantity, book.timestamp)

	def _fill_from_trade(self, order: Order, trade: Trade, book: OrderBook) -> list[Fill] | None:
		"""Fill a queued order with what a trade has left after the shares before it."""
		limit = order.limit_price
		if limit is None or not order.is_queued:
			return None
		if trade.aggressor == order.side or not _is_within_limit(order.side, limit, trade.price):
			return []
		if trade.price != limit:  # it went past the order, so the line is gone
			ahead = 0.0
		elif order.queue_ahead is None:
			return []
		else:
			ahead = order.queue_ahead
		size = book.trade_size_left  # your earlier orders may have taken part of it
		order.join_queue(shares_ahead=max(ahead - size, 0.0))
		quantity = min(order.remaining_quantity, size - ahead)
		return self._fill_queued(order, limit, quantity, trade.timestamp)

	def _fill_queued(
		self, order: Order, limit: float, quantity: float, ts: Timestamp
	) -> list[Fill]:
		"""Fill at the limit price: whoever trades with a queued order accepts its price."""
		return [_build_fill(order, limit, ts, quantity=quantity)] if quantity > 0 else []

	def _walk_book(self, order: Order, levels: Iterable[BookLevel], ts: Timestamp) -> list[Fill]:
		"""Fill up to the available depth at its volume-weighted average price."""
		remaining = order.remaining_quantity
		filled = 0.0
		total = 0.0
		for price, size in levels:
			take = min(remaining, size)
			filled += take
			total += take * price
			remaining -= take
			if remaining <= 0:
				break
		if filled <= 0:
			return []
		return [_build_fill(order, total / filled, ts, quantity=filled)]


def _cross_stop(order: Order, prices: PriceRange) -> float | None:
	"""Return the price at which the market reached the stop, or None if it didn't.

	That is the open if the market jumped over the stop.
	"""
	if order.side == OrderSide.BUY:
		stop = order.follow_price(prices.low)
		return None if stop is None or prices.high < stop else max(stop, prices.open)
	stop = order.follow_price(prices.high)
	return None if stop is None or prices.low > stop else min(stop, prices.open)


def _is_within_limit(side: OrderSide, limit: float, price: float) -> bool:
	return price <= limit if side == OrderSide.BUY else price >= limit


def _build_fill(
	order: Order, price: float, ts: Timestamp, *, quantity: float | None = None
) -> Fill:
	"""Fill all that is left of the order, unless you give a quantity."""
	return Fill(
		order_id=order.order_id,
		instrument=order.instrument,
		side=order.side,
		quantity=order.remaining_quantity if quantity is None else quantity,
		price=price,
		timestamp=ts,
	)
