from dataclasses import dataclass, fields
from enum import Enum

from pandas import Timestamp

from pyquant.core.instrument import Instrument
from pyquant.core.order import OrderSide


@dataclass(kw_only=True)
class Trade:
	"""A trade booked by Broker after a fill clears the affordability check."""

	instrument: Instrument
	side: OrderSide
	quantity: float
	price: float
	commission: float
	timestamp: Timestamp
	order_id: str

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
