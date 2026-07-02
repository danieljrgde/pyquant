from dataclasses import dataclass, fields
from enum import Enum

from pandas import Timestamp

from pyquant.core.instrument import Instrument
from pyquant.core.order import OrderSide


@dataclass(frozen=True)
class Fill:
	"""Execution record produced by a FillPolicy. Carries price, quantity, and side."""

	order_id: str
	instrument: Instrument
	side: OrderSide
	quantity: float
	price: float
	timestamp: Timestamp

	def to_dict(self) -> dict:
		d = {}
		for f in fields(self):
			val = getattr(self, f.name)
			if f.name == "instrument":
				d["symbol"] = val.symbol
			elif isinstance(val, Enum):
				d[f.name] = val.value
			else:
				d[f.name] = val
		return d
