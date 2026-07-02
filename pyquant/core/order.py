import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, fields
from datetime import date
from enum import Enum

from pandas import Timestamp

from pyquant.core.instrument import Instrument

# -------------------------------- #
# --- ENUMS ---------------------- #
# -------------------------------- #


class OrderSide(Enum):
	BUY = "BUY"
	SELL = "SELL"


class OrderType(Enum):
	MARKET = "MARKET"
	LIMIT = "LIMIT"
	STOP = "STOP"
	STOP_LIMIT = "STOP_LIMIT"
	TRAILING_STOP = "TRAILING_STOP"


class TimeInForce(Enum):
	GTC = "GTC"   # rests until filled or cancelled
	DAY = "DAY"   # cancelled if not filled by end of day
	IOC = "IOC"   # immediate-or-cancel: execute now or cancel remainder
	FOK = "FOK"   # fill-or-kill: fill the full quantity now or cancel
	GTD = "GTD"   # good-till-date: rests until the expiry date


class OrderStatus(Enum):
	PENDING = "PENDING"    # created, not yet placed
	OPEN = "OPEN"          # placed, waiting to settle on the next bar
	FILLED = "FILLED"
	REJECTED = "REJECTED"  # couldn't be afforded
	CANCELLED = "CANCELLED"


# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


@dataclass(kw_only=True)
class Order(ABC):
	"""Base for all order types. Subclass to define a new order type."""

	instrument: Instrument
	side: OrderSide
	quantity: float
	timestamp: Timestamp
	time_in_force: TimeInForce = TimeInForce.GTC
	expiry: date | None = None              # GTD expiry date
	order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
	status: OrderStatus = OrderStatus.PENDING
	reject_reason: str | None = None

	@property
	@abstractmethod
	def order_type(self) -> OrderType: ...

	def to_dict(self) -> dict:
		d: dict = {"type": self.order_type.value}
		for f in fields(self):
			if f.name.startswith("_"):
				continue
			val = getattr(self, f.name)
			if f.name == "instrument":
				d["symbol"] = val.symbol
			elif isinstance(val, Enum):
				d[f.name] = val.value
			else:
				d[f.name] = val
		return d


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


@dataclass(kw_only=True)
class MarketOrder(Order):
	"""Fills at the current market price on the next event."""

	@property
	def order_type(self) -> OrderType:
		return OrderType.MARKET


@dataclass(kw_only=True)
class LimitOrder(Order):
	"""Fills only when the market crosses the limit price."""

	limit_price: float

	@property
	def order_type(self) -> OrderType:
		return OrderType.LIMIT


@dataclass(kw_only=True)
class StopOrder(Order):
	"""Triggers a market fill when price crosses the stop level."""

	stop_price: float

	@property
	def order_type(self) -> OrderType:
		return OrderType.STOP


@dataclass(kw_only=True)
class StopLimitOrder(Order):
	"""Triggers a limit fill when price crosses the stop level."""

	stop_price: float
	limit_price: float

	@property
	def order_type(self) -> OrderType:
		return OrderType.STOP_LIMIT


@dataclass(kw_only=True)
class TrailingStopOrder(Order):
	"""Trails price movement and triggers when it retraces by the trail amount."""

	trail_amount: float | None = None   # absolute distance from peak
	trail_pct: float | None = None      # fraction of peak price
	_peak_price: float | None = field(default=None, init=False, repr=False)

	def __post_init__(self) -> None:
		if (self.trail_amount is None) == (self.trail_pct is None):
			raise ValueError(
				"Exactly one of trail_amount or trail_pct must be set."
			)

	def compute_trail(self) -> float:
		"""Distance from peak that triggers the stop. Called only after peak is set."""
		if self.trail_amount is not None:
			return self.trail_amount
		return self._peak_price * self.trail_pct

	@property
	def order_type(self) -> OrderType:
		return OrderType.TRAILING_STOP
