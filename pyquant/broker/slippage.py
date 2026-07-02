from abc import ABC, abstractmethod

from pyquant.core.order import Order, OrderSide
from pyquant.event.event import OHLCV, MarketEvent

# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


class Slippage(ABC):
	"""Plugin boundary for fill price adjustment after spread estimation.

	Subclass this to model how order size or market conditions move the fill
	price away from the raw bid/ask. The bid and ask passed in are already
	spread-adjusted; return the final execution price.
	"""

	@abstractmethod
	def apply(
		self, order: Order, bid: float, ask: float, event: MarketEvent
	) -> float: ...


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


class FixedSlippage(Slippage):
	"""Fixed percentage on top of spread-adjusted price. Works with any data type."""

	def __init__(self, slippage_pct: float = 0.001):
		self.slippage_pct = slippage_pct

	def apply(self, order: Order, bid: float, ask: float, _event: MarketEvent) -> float:
		if order.side == OrderSide.BUY:
			return ask * (1 + self.slippage_pct)
		return bid * (1 - self.slippage_pct)


class VolumeSlippage(Slippage):
	"""Scales slippage by the order's share of bar volume."""

	def __init__(self, impact: float = 0.1):
		self.impact = impact

	def apply(self, order: Order, bid: float, ask: float, event: OHLCV) -> float:
		vol_pct = order.quantity / event.volume if event.volume else 0.0
		if order.side == OrderSide.BUY:
			return ask * (1 + self.impact * vol_pct)
		return bid * (1 - self.impact * vol_pct)
