from enum import IntEnum

from pandas import Timestamp

from pyquant.events import Event, Session, SessionChange, Split
from pyquant.market.instrument import Instrument
from pyquant.market.order_book import BookSnapshot, BookUpdate, OrderBook
from pyquant.market.prices import Bar, MarketEvent, Quote, Trade


class DataDetail(IntEnum):
	"""How much the data of a symbol shows, from least to most."""

	BARS = 1
	TRADES = 2
	BOOK = 3  #: quotes or an order book


class Market:
	"""The latest known state of the market, by symbol.

	A symbol is missing until the first event that says something about it, so check with
	`in` if you aren't sure. In a strategy, you get it as `self.market`.

	Example:
		>>> from pyquant import Bar, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         if "AAPL" in self.market.prices:
		...             price = self.market.prices["AAPL"]
	"""

	def __init__(self) -> None:
		self.prices: dict[str, float] = {}  #: the last trade or close, or the middle of bid and ask
		self.quotes: dict[str, Quote] = {}  #: the last quote
		self.books: dict[str, OrderBook] = {}  #: live order books, from snapshots and updates
		self.sessions: dict[str, Session] = {}  #: for symbols with a `SessionChange` so far
		self.instruments: dict[str, Instrument] = {}  # as the latest data describes them
		self.detail: dict[str, DataDetail] = {}  # the most detailed data seen so far
		self.volume_used: dict[str, float] = {}  # what your orders took of the last bar or trade
		self.previous_bar_times: dict[str, Timestamp] = {}  # of the bar before the last one
		self._last_bar_times: dict[str, Timestamp] = {}
		self._quote_books: dict[str, OrderBook] = {}  # for symbols without an order book

	def find_book(self, symbol: str) -> OrderBook | None:
		"""Return the order book of a symbol, even if the data only has quotes.

		Args:
			symbol: The symbol to look for.

		Returns:
			The live order book, or else one with a single level from the last quote. None if
			there was neither.
		"""
		return self.books.get(symbol) or self._quote_books.get(symbol)

	# --- ENGINE-FACING ---

	def update(self, event: Event) -> None:
		"""Take in an event. Events that aren't about the market change nothing.

		Raises:
			ValueError: If a BookUpdate comes before the first BookSnapshot.
		"""
		match event:
			case MarketEvent():
				self._update_prices(event)
			case SessionChange():
				self.sessions[event.symbol] = event.session
			case Split():
				self._adjust_for_split(event)
			case _:
				pass

	def _update_prices(self, event: MarketEvent) -> None:
		symbol = event.symbol
		self.instruments[symbol] = event.instrument
		price = event.last_price
		match event:
			case Bar():
				self._note_detail(symbol, DataDetail.BARS)
				self.volume_used[symbol] = 0.0
				if symbol in self._last_bar_times:
					self.previous_bar_times[symbol] = self._last_bar_times[symbol]
				self._last_bar_times[symbol] = event.timestamp
			case Quote():
				self._note_detail(symbol, DataDetail.BOOK)
				self.quotes[symbol] = event
				_apply(event, self._quote_books)
			case Trade():
				self._note_detail(symbol, DataDetail.TRADES)
				self.volume_used[symbol] = 0.0
				if book := self.find_book(symbol):
					book.record_trade(event)
			case BookSnapshot():
				self._note_detail(symbol, DataDetail.BOOK)
				_apply(event, self.books)
				price = self.books[symbol].mid_price
			case BookUpdate():
				if symbol not in self.books:
					raise ValueError(
						f"A BookUpdate for {symbol} came at {event.timestamp}, but there is no "
						"book to update. Send a BookSnapshot first, also after a split."
					)
				self.books[symbol].update(event)
				price = self.books[symbol].mid_price
			case _:
				pass
		if price is not None:
			self.prices[symbol] = price

	def _note_detail(self, symbol: str, detail: DataDetail) -> None:
		self.detail[symbol] = max(detail, self.detail.get(symbol, detail))

	def _adjust_for_split(self, split: Split) -> None:
		"""Rescale the price. Quotes and books are dropped: their orders no longer exist."""
		if split.symbol in self.prices:
			self.prices[split.symbol] /= split.ratio
		self.quotes.pop(split.symbol, None)
		self.books.pop(split.symbol, None)
		self._quote_books.pop(split.symbol, None)


def _apply(event: BookSnapshot | Quote, books: dict[str, OrderBook]) -> None:
	"""Update the symbol's book, or start one. A live book stays the same object."""
	symbol = event.symbol
	if symbol in books:
		books[symbol].update(event)
	else:
		books[symbol] = OrderBook(event)
