"""Events that carry prices: bars, trades, quotes and exchange rates."""

from typing import Any, Self

from pydantic import Field, model_validator

from pyquant.events import Event
from pyquant.market.instrument import Instrument
from pyquant.orders import OrderSide


class MarketEvent(Event):
	"""Base for events about the market of one instrument. Orders can fill on them."""

	instrument: Instrument  #: what it's about

	@property
	def symbol(self) -> str:
		"""The symbol of its instrument."""
		return self.instrument.symbol

	@property
	def last_price(self) -> float | None:
		"""The price this event puts on the instrument. None if it doesn't say."""
		return None


class Bar(MarketEvent):
	"""The prices and the volume of one period, such as a day or a minute.

	If your prices are in a table, create a bar for each row, as in the second example.

	Raises:
		ValueError: If `open` or `close` lies outside of `low` and `high`.

	Example:
		>>> from pyquant import Bar, Stock
		>>> bar = Bar(
		...     instrument=Stock(symbol="AAPL"),
		...     timestamp="2024-01-02",
		...     open=187.2,
		...     high=188.4,
		...     low=183.9,
		...     close=185.6,
		...     volume=82_488_700,
		... )
		>>> bar.symbol, bar.close
		('AAPL', 185.6)

		All bars of a table:

		>>> from pyquant import EventStream
		>>> from sample_data import make_prices  # made-up prices, from the examples folder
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
	"""

	open: float  #: the first price
	high: float  #: the highest price
	low: float  #: the lowest price
	close: float  #: the last price
	volume: float = Field(ge=0)  #: how many shares or contracts were traded
	extra: dict[Any, Any] = Field(default_factory=dict)  #: any other data, such as your own signals

	@model_validator(mode="after")
	def _check_range(self) -> Self:
		# Tolerates the rounding noise common in split- or dividend-adjusted data
		slack = 1e-6 * max(abs(self.high), abs(self.low))
		low, high = self.low - slack, self.high + slack
		if not (low <= self.open <= high and low <= self.close <= high):
			raise ValueError("open and close must lie between low and high.")
		return self

	@property
	def last_price(self) -> float:
		"""The same as `close`."""
		return self.close

	def in_new_shares(self, ratio: float) -> Bar:
		"""Return the bar as it would look if a split had come before it.

		Args:
			ratio: New shares per old share, as in `Split`.

		Returns:
			A new bar, with lower prices and a higher volume if the ratio is above 1.
		"""
		prices = {name: getattr(self, name) / ratio for name in ("open", "high", "low", "close")}
		return self.model_copy(update=prices | {"volume": self.volume * ratio})


class Trade(MarketEvent):
	"""A trade between others in the market. Your own trades are fills.

	Example:
		>>> from pyquant import Stock, Trade
		>>> trade = Trade(
		...     instrument=Stock(symbol="AAPL"),
		...     timestamp="2024-01-02 09:30:01",
		...     price=187.15,
		...     size=300,
		... )
	"""

	price: float  #: the price they agreed on
	size: float = Field(gt=0)  #: how many shares or contracts
	aggressor: OrderSide | None = None  #: the side that started it, if the data says

	@property
	def last_price(self) -> float:
		"""The same as `price`."""
		return self.price


class Quote(MarketEvent):
	"""The best bid and ask, with their sizes (level 1).

	A size of 0 means that nobody is on that side. Its price then has no meaning.

	Example:
		>>> from pyquant import Quote, Stock
		>>> quote = Quote(
		...     instrument=Stock(symbol="AAPL"),
		...     timestamp="2024-01-02 09:30",
		...     bid=99.5,
		...     bid_size=300,
		...     ask=100.5,
		...     ask_size=200,
		... )
		>>> quote.last_price
		100.0
	"""

	bid: float  #: the highest price someone wants to buy at
	bid_size: float = Field(ge=0)  #: how much they want at the bid
	ask: float  #: the lowest price someone wants to sell at
	ask_size: float = Field(ge=0)  #: how much they offer at the ask

	@property
	def last_price(self) -> float | None:
		"""Halfway between bid and ask. None if one side is empty."""
		if not self.bid_size or not self.ask_size:
			return None
		return (self.bid + self.ask) / 2
