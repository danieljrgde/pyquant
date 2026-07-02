from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from enum import Enum

from pyquant.core.currency import Currency

# -------------------------------- #
# --- ENUMS ---------------------- #
# -------------------------------- #


class OptionType(Enum):
	CALL = "CALL"
	PUT = "PUT"


# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


@dataclass(kw_only=True)
class Instrument(ABC):
	"""Plugin boundary for tradeable instruments. Subclass to add a new asset class."""

	symbol: str
	currency: Currency = Currency.USD

	@abstractmethod
	def get_multiplier(self) -> float: ...


# -------------------------------- #
# --- MECHANISM ------------------ #
# -------------------------------- #


class Spot(Instrument, ABC):
	"""Marker for spot instruments. Settles immediately at current market price."""


@dataclass(kw_only=True)
class Derivative(Instrument, ABC):
	"""Marker for contract-based instruments with a notional multiplier and expiry."""

	contract_size: float = 1.0
	expiry: date | None = None

	def get_multiplier(self) -> float:
		return self.contract_size


# -------------------------------- #
# --- ASSET CLASSES -------------- #
# -------------------------------- #


class Equity(Instrument, ABC):
	"""Marker for equity instruments (stocks, ETFs)."""


class Crypto(Instrument, ABC):
	"""Marker for cryptocurrency instruments."""


class Commodity(Instrument, ABC):
	"""Marker for commodity instruments."""


@dataclass(kw_only=True)
class FX(Instrument, ABC):
	"""Marker for foreign exchange instruments. Multiplier equals lot_size."""

	lot_size: float = 100_000.0

	def get_multiplier(self) -> float:
		return self.lot_size


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


@dataclass(kw_only=True)
class Stock(Equity, Spot):
	"""Listed equity on a central exchange."""

	def get_multiplier(self) -> float:
		return 1.0


@dataclass(kw_only=True)
class ETF(Equity, Spot):
	"""Exchange-traded fund. Use in place of Stock for ETF-specific dispatch."""

	def get_multiplier(self) -> float:
		return 1.0


@dataclass(kw_only=True)
class SpotCrypto(Crypto, Spot):
	"""Cryptocurrency spot instrument. Supports fractional quantities."""

	def get_multiplier(self) -> float:
		return 1.0


@dataclass(kw_only=True)
class ForexPair(FX, Spot):
	"""FX spot currency pair. The `currency` field is the quote (P&L) currency."""


@dataclass(kw_only=True)
class Future(Derivative):
	"""Futures contract. P&L per unit = price_change * contract_size."""


@dataclass(kw_only=True)
class Option(Derivative):
	"""Options contract on an underlying instrument.

	The engine treats option prices as a standard price series; contract
	lifecycle events (exercise, assignment, expiry) are not modeled.
	"""

	underlying: str
	strike: float
	option_type: OptionType
