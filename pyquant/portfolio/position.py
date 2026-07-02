from dataclasses import dataclass
from enum import Enum

from pandas import Timestamp

from pyquant.core.instrument import Instrument


class Direction(Enum):
	LONG = "LONG"
	SHORT = "SHORT"


@dataclass(kw_only=True)
class Position:
	"""Open position for one instrument. Quantity is signed; positive = long."""

	instrument: Instrument
	quantity: float  # SIGNED: + long, - short
	avg_entry_price: float
	opened_at: Timestamp
	entry_commission: float = 0.0

	@property
	def side(self) -> Direction:
		return Direction.LONG if self.quantity >= 0 else Direction.SHORT

	def market_value(self, price: float) -> float:
		"""Signed — a short position is a negative asset."""
		return self.quantity * price * self.instrument.get_multiplier()

	def unrealized_pnl(self, price: float) -> float:
		mult = self.instrument.get_multiplier()
		return self.quantity * (price - self.avg_entry_price) * mult
