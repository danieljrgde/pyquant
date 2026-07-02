from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from heapq import merge

from pandas import Timestamp

from pyquant.core.currency import Currency
from pyquant.core.instrument import Instrument

# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


@dataclass(kw_only=True)
class Event:
	"""Base for all events in the system. Every event carries a timestamp."""

	timestamp: Timestamp


# -------------------------------- #
# --- MARKET EVENTS -------------- #
# -------------------------------- #


@dataclass(kw_only=True)
class MarketEvent(Event, ABC):
	"""Base for events that carry price information for a specific instrument."""

	instrument: Instrument

	@property
	@abstractmethod
	def last_price(self) -> float: ...


@dataclass(kw_only=True)
class OHLCV(MarketEvent):
	"""Open/high/low/close/volume bar. Standard for daily and intraday backtests."""

	open: float
	high: float
	low: float
	close: float
	volume: float
	extra: dict = field(default_factory=dict)

	@property
	def last_price(self) -> float:
		return self.close


@dataclass(kw_only=True)
class Tick(MarketEvent):
	"""Single trade print with real bid/ask. Use for tick-level backtests."""

	price: float  # last traded price
	volume: float
	bid: float
	ask: float

	@property
	def last_price(self) -> float:
		return self.price


@dataclass(kw_only=True)
class OrderBookSnapshot(MarketEvent):
	"""Full level-2 order book snapshot. Use for microstructure-aware backtests."""

	bids: list[tuple[float, float]]  # [(price, size), ...] best first
	asks: list[tuple[float, float]]

	@property
	def last_price(self) -> float:
		return (self.bids[0][0] + self.asks[0][0]) / 2


# -------------------------------- #
# --- CORPORATE EVENTS ----------- #
# -------------------------------- #


@dataclass(kw_only=True)
class SplitEvent(Event):
	"""Stock split corporate action. Adjusts open order quantities and limit prices."""

	symbol: str
	ratio: float  # 2.0 = 2-for-1 (shares x2, price /2)


@dataclass(kw_only=True)
class DividendEvent(Event):
	"""Cash dividend corporate action. Credits or debits cash by position size."""

	symbol: str
	amount_per_share: float


# -------------------------------- #
# --- SESSION EVENTS ------------- #
# -------------------------------- #


class Session(Enum):
	PRE_MARKET = "PRE_MARKET"
	REGULAR = "REGULAR"
	POST_MARKET = "POST_MARKET"
	CLOSED = "CLOSED"


@dataclass(kw_only=True)
class SessionChangeEvent(Event):
	"""Signals that a symbol has transitioned to a new trading session."""

	symbol: str
	session: Session


@dataclass(kw_only=True)
class FXEvent(Event):
	"""FX rate update for multi-currency portfolio valuation.

	Follows standard quoting: base is the foreign currency, quote is the
	pricing currency. rate = units of quote per 1 unit of base.
	"""

	base: Currency    # foreign currency (e.g. Currency.EUR in EUR/USD)
	quote: Currency   # pricing currency (e.g. Currency.USD in EUR/USD)
	rate: float       # units of quote per 1 unit of base


# -------------------------------- #
# --- UTILITIES ------------------ #
# -------------------------------- #


def merge_streams(*feeds):
	"""Merge already-sorted event generators into one ascending stream.

	Each feed MUST be pre-sorted — violating this silently breaks the
	no-look-ahead guarantee.
	"""
	return merge(*feeds, key=lambda e: e.timestamp)
