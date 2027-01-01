"""The order book of an instrument (level 2), and the events that change it."""

from bisect import bisect_left, insort
from collections.abc import Iterable, Iterator
from typing import Annotated, NamedTuple

from pandas import Timestamp
from pydantic import Field

from pyquant.market.instrument import Instrument
from pyquant.market.prices import MarketEvent, Quote, Trade
from pyquant.orders import OrderSide


class BookLevel(NamedTuple):
	"""What the order book offers at one price.

	Args:
		price: The price.
		size: How many shares or contracts are wanted or offered there.

	Example:
		>>> from pyquant import BookLevel
		>>> price, size = BookLevel(99.9, 300)
	"""

	price: float
	size: Annotated[float, Field(ge=0)]


class BookSnapshot(MarketEvent):
	"""The full order book at one moment. It replaces what was known before.

	Example:
		>>> from pyquant import BookLevel, BookSnapshot, Stock
		>>> snapshot = BookSnapshot(
		...     instrument=Stock(symbol="AAPL"),
		...     timestamp="2024-01-02 09:30",
		...     bids=[BookLevel(99.9, 300), BookLevel(99.8, 500)],
		...     asks=[BookLevel(100.1, 200), BookLevel(100.2, 400)],
		... )
	"""

	bids: list[BookLevel]  #: what others want to buy, in any order
	asks: list[BookLevel]  #: what others want to sell, in any order


class BookUpdate(MarketEvent):
	"""The levels that changed, with their new sizes. A size of 0 removes the level.

	It needs an earlier `BookSnapshot` of the same symbol.

	Example:
		The offer at 100.1 is gone:

		>>> from pyquant import BookLevel, BookUpdate, Stock
		>>> update = BookUpdate(
		...     instrument=Stock(symbol="AAPL"),
		...     timestamp="2024-01-02 09:31",
		...     asks=[BookLevel(100.1, 0)],
		... )
	"""

	bids: list[BookLevel] = Field(default_factory=list)  #: bids that changed
	asks: list[BookLevel] = Field(default_factory=list)  #: asks that changed


class OrderBook:
	"""The live order book of one instrument. It changes as events arrive.

	You get it in `Strategy.on_book()` and from `Market.books`. It shows the market as the
	data has it. In a backtest, it also remembers which of those shares your own orders
	took, so they can't be taken twice.

	Args:
		event: What to start with.

	Example:
		>>> from pyquant import BookLevel, BookSnapshot, OrderBook, OrderSide, Stock
		>>> book = OrderBook(
		...     BookSnapshot(
		...         instrument=Stock(symbol="AAPL"),
		...         timestamp="2024-01-02 09:30",
		...         bids=[BookLevel(99.5, 300), BookLevel(99.0, 500)],
		...         asks=[BookLevel(100.5, 200), BookLevel(101.0, 400)],
		...     )
		... )
		>>> book.best_ask
		BookLevel(price=100.5, size=200.0)
		>>> book.mid_price
		100.0
		>>> book.size_ahead(OrderSide.BUY, 99.0)
		500.0
	"""

	def __init__(self, event: BookSnapshot | Quote) -> None:
		self.instrument: Instrument = event.instrument  #: what it trades
		self.timestamp: Timestamp = event.timestamp  #: time of the last change
		self._bids = _BookSide()
		self._asks = _BookSide()
		self._trade_size_left = 0.0  # of the last trade
		self.update(event)

	@property
	def bids(self) -> list[BookLevel]:
		"""All bids, best first."""
		return self._bids.levels()[::-1]

	@property
	def asks(self) -> list[BookLevel]:
		"""All asks, best first."""
		return self._asks.levels()

	@property
	def best_bid(self) -> BookLevel | None:
		"""The highest bid, which you get if you sell now. None if nobody is buying."""
		return self._bids.highest()

	@property
	def best_ask(self) -> BookLevel | None:
		"""The lowest ask, which you pay if you buy now. None if nobody is selling."""
		return self._asks.lowest()

	@property
	def mid_price(self) -> float | None:
		"""Halfway between the best bid and ask. None if one side is empty."""
		bid, ask = self.best_bid, self.best_ask
		if bid is None or ask is None:
			return None
		return (bid.price + ask.price) / 2

	def size_ahead(self, side: OrderSide, price: float) -> float | None:
		"""Return the shares in line before an order that joins its own side at a price.

		Args:
			side: Whether the order buys or sells.
			price: Its limit price.

		Returns:
			The number of shares, or None if the price is further away than the data shows.
		"""
		own_side = self._bids if side == OrderSide.BUY else self._asks
		if size := own_side.size_at(price):
			return size
		lowest, highest = own_side.lowest(), own_side.highest()
		if lowest is None or highest is None:
			return 0.0
		is_beyond = price < lowest.price if side == OrderSide.BUY else price > highest.price
		return None if is_beyond else 0.0

	# --- ENGINE-FACING ---

	@property
	def trade_size_left(self) -> float:
		"""What your orders haven't taken yet of the last trade."""
		return self._trade_size_left

	def update(self, event: BookSnapshot | BookUpdate | Quote) -> None:
		self.timestamp = event.timestamp
		match event:
			case BookSnapshot():
				self._bids.replace(event.bids)
				self._asks.replace(event.asks)
			case Quote():  # a book with one level
				self._bids.replace([BookLevel(event.bid, event.bid_size)])
				self._asks.replace([BookLevel(event.ask, event.ask_size)])
			case BookUpdate():
				for level in event.bids:
					self._bids.set_level(level)
				for level in event.asks:
					self._asks.set_level(level)

	def record_trade(self, trade: Trade) -> None:
		self._trade_size_left = trade.size

	def available(self, side: OrderSide) -> Iterator[BookLevel]:
		"""Yield what an order can still trade against, best price first."""
		if side == OrderSide.BUY:
			return self._asks.available(best_is_lowest=True)
		return self._bids.available(best_is_lowest=False)

	def use_shares(self, side: OrderSide, quantity: float) -> None:
		"""Mark shares as taken by your order, from the best price on.

		They stay taken until the data shows another size at that price.
		"""
		if side == OrderSide.BUY:
			self._asks.use(quantity, best_is_lowest=True)
		else:
			self._bids.use(quantity, best_is_lowest=False)

	def use_trade(self, quantity: float) -> None:
		self._trade_size_left -= quantity


class _BookSide:
	"""The levels of one side. Prices stay sorted, so the best one is found at once."""

	def __init__(self) -> None:
		self._sizes: dict[float, float] = {}  # by price
		self._prices: list[float] = []
		self._taken: dict[float, float] = {}  # by price, what your own orders used

	def replace(self, levels: Iterable[BookLevel]) -> None:
		sizes = {price: size for price, size in levels if size}
		self._taken = {
			price: taken
			for price, taken in self._taken.items()
			if sizes.get(price) == self._sizes[price]
		}
		self._sizes = sizes
		self._prices = sorted(sizes)

	def set_level(self, level: BookLevel) -> None:
		price, size = level
		if size == self.size_at(price):
			return
		self._taken.pop(price, None)
		if not size:
			del self._sizes[price]
			del self._prices[bisect_left(self._prices, price)]
			return
		if price not in self._sizes:
			insort(self._prices, price)
		self._sizes[price] = size

	def size_at(self, price: float) -> float:
		"""The size shown at a price. 0 if there is no such level."""
		return self._sizes.get(price, 0.0)

	def levels(self) -> list[BookLevel]:
		"""All levels, lowest price first."""
		return [BookLevel(price, self._sizes[price]) for price in self._prices]

	def lowest(self) -> BookLevel | None:
		return self._level(0) if self._prices else None

	def highest(self) -> BookLevel | None:
		return self._level(-1) if self._prices else None

	def available(self, *, best_is_lowest: bool) -> Iterator[BookLevel]:
		"""Yield the levels that aren't used up, with what is left of them."""
		for price in self._prices if best_is_lowest else reversed(self._prices):
			left = self._sizes[price] - self._taken.get(price, 0.0)
			if left > 0:
				yield BookLevel(price, left)

	def use(self, quantity: float, *, best_is_lowest: bool) -> None:
		for price, left in self.available(best_is_lowest=best_is_lowest):
			if quantity < left:
				self._taken[price] = self._taken.get(price, 0.0) + quantity
				return
			self._taken[price] = self._sizes[price]
			quantity -= left

	def _level(self, index: int) -> BookLevel:
		price = self._prices[index]
		return BookLevel(price, self._sizes[price])
