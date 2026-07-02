from abc import ABC, abstractmethod

from pyquant.event.event import OHLCV, MarketEvent, OrderBookSnapshot, Tick

# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


class Spread(ABC):
	"""Plugin boundary for bid/ask price estimation. Subclass for your data type."""

	@abstractmethod
	def get_bid_ask(self, event: MarketEvent) -> tuple[float, float]: ...


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


class FixedSpread(Spread):
	"""Estimates spread around last_price using a fixed percentage."""

	def __init__(self, spread_pct: float = 0.0005):
		self.spread_pct = spread_pct

	def get_bid_ask(self, event: OHLCV) -> tuple[float, float]:
		half = event.last_price * self.spread_pct / 2
		return event.last_price - half, event.last_price + half


class QuotedSpread(Spread):
	"""Uses the real quoted bid/ask from tick data. No estimation needed."""

	def get_bid_ask(self, event: Tick) -> tuple[float, float]:
		return event.bid, event.ask


class TopOfBookSpread(Spread):
	"""Uses best bid/ask at level 0 of the order book."""

	def get_bid_ask(self, event: OrderBookSnapshot) -> tuple[float, float]:
		return event.bids[0][0], event.asks[0][0]
