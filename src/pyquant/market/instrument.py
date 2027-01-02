from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import date
from enum import Enum, StrEnum
from typing import Self, override

from pydantic import Field, model_validator

from pyquant.model import Model

# Half of what opening takes. For stocks with 2x leverage that gives the 25% US rule.
KEEP_SHARE = 0.5


class Currency(StrEnum):
	"""The currencies an account can hold, by their usual three-letter code."""

	USD = "USD"  #: US dollar
	EUR = "EUR"  #: euro
	GBP = "GBP"  #: British pound
	JPY = "JPY"  #: Japanese yen
	CHF = "CHF"  #: Swiss franc
	CAD = "CAD"  #: Canadian dollar
	AUD = "AUD"  #: Australian dollar


class OptionType(Enum):
	"""Whether an option gives the right to buy (call) or to sell (put)."""

	CALL = "CALL"  #: the right to buy, which gains when the price rises
	PUT = "PUT"  #: the right to sell, which gains when the price falls


class Instrument(Model, ABC):
	"""Something you can trade. Subclass it, or one of its children, for a new kind.

	An instrument is only a description, without a price or a position. Two with the same
	content are equal. It also knows what a quantity is worth, and how much margin it needs.

	Example:
		A bond, with its price in percent of 1,000 dollars:

		>>> from pyquant import Spot
		>>> class Bond(Spot):
		...     @property
		...     def multiplier(self) -> float:
		...         return 10.0
		>>> Bond(symbol="US10Y").value(quantity=5, price=98.5)
		4925.0
	"""

	symbol: str  #: identifies it everywhere, so it must be unique
	currency: Currency = Currency.USD  #: what its price is in

	@property
	@abstractmethod
	def multiplier(self) -> float:
		"""What a price change of 1 is worth, per unit held.

		That is 1 for a stock, and the contract size for a future.
		"""

	def value(self, quantity: float, price: float) -> float:
		r"""Return what a quantity is worth at a price.

		.. math::

			\text{value} = \text{quantity} \times \text{price} \times \text{multiplier}

		Args:
			quantity: How many units. Negative for a short.
			price: The price of one unit.

		Returns:
			The value, in the currency of the instrument.
		"""
		return quantity * price * self.multiplier

	@property
	def is_paid_upfront(self) -> bool:
		"""Whether you pay the full value when you buy. Only futures don't."""
		return True

	def margin_to_open(self, quantity: float, price: float, leverage: float) -> float:
		r"""Return the equity you need to open a position, long or short.

		.. math::

			\text{margin} = \frac{|\text{value}|}{\text{leverage}}

		Args:
			quantity: How many units.
			price: The price of one unit.
			leverage: The leverage of the account.

		Returns:
			The amount, in the currency of the instrument.
		"""
		return abs(self.value(quantity, price)) / leverage

	def margin_to_keep(self, quantity: float, price: float, leverage: float) -> float:
		"""Return the equity you need to keep a position. With less, the broker closes it.

		It's half of what opening takes, unless a future has a margin of its own.

		Args:
			quantity: How many units.
			price: The price of one unit.
			leverage: The leverage of the account.

		Returns:
			The amount, in the currency of the instrument.
		"""
		return KEEP_SHARE * self.margin_to_open(quantity, price, leverage)

	def is_same_as(self, other: Instrument) -> bool:
		"""Return whether both describe the same thing. Orders only fill on data of their own.

		Args:
			other: The instrument to compare with.

		Returns:
			True if they're equal. Futures may differ in their margins, which change over time.
		"""
		return self == other

	def is_expired(self, today: date) -> bool:
		"""Return whether it stopped existing before today. Most instruments never do.

		Args:
			today: The date to check.

		Returns:
			True from the day after its expiry.
		"""
		return False

	def settlement_price(self, prices: Mapping[str, float]) -> float | None:
		"""Return what it pays per unit at expiry.

		Args:
			prices: The last price of each symbol.

		Returns:
			The price, or None if it can't be known from these prices.
		"""
		return prices.get(self.symbol)


class Spot(Instrument, ABC):
	"""Base for what you own outright, such as stocks. Subclass it for a new kind.

	To sell it without holding it, you borrow it first. That needs
	`Broker(short_selling=True)`.
	"""

	@property
	def multiplier(self) -> float:
		return 1.0


class Derivative(Instrument, ABC):
	"""Base for contracts on something else, with a size and an expiry."""

	#: how much of the underlying one contract covers
	contract_size: float = Field(default=1.0, gt=0)
	expiry: date | None = None  #: the last day it can be traded; None if it never ends

	@property
	def multiplier(self) -> float:
		return self.contract_size

	@override
	def is_expired(self, today: date) -> bool:
		return self.expiry is not None and today > self.expiry


class Stock(Spot):
	"""A share of a company.

	Example:
		>>> from pyquant import Currency, Stock
		>>> apple = Stock(symbol="AAPL")
		>>> sap = Stock(symbol="SAP", currency=Currency.EUR)
		>>> apple.value(quantity=10, price=185)
		1850.0
	"""


class ETF(Spot):
	"""An exchange-traded fund. It trades just like a stock.

	Example:
		>>> from pyquant import ETF
		>>> spy = ETF(symbol="SPY")
	"""


class SpotCrypto(Spot):
	"""A cryptocurrency that you own outright. Quantities can be fractions, as everywhere.

	Crypto trades every day, so use `periods_per_year=365` in `Backtest.run()`.

	Example:
		>>> from pyquant import SpotCrypto
		>>> bitcoin = SpotCrypto(symbol="BTC")
		>>> bitcoin.value(quantity=0.05, price=60_000)
		3000.0
	"""


class ForexPair(Spot):
	"""A currency pair, traded in lots.

	To hold several currencies in your account, you need `FXRate` events instead.

	Example:
		Dollars per euro. One lot is 100,000 euros:

		>>> from pyquant import Currency, ForexPair
		>>> pair = ForexPair(symbol="EURUSD", currency=Currency.USD)
		>>> round(pair.value(quantity=0.1, price=1.10))
		11000
	"""

	lot_size: float = Field(default=100_000.0, gt=0)  #: units of the base currency in one lot

	@property
	def multiplier(self) -> float:
		return self.lot_size


class Future(Derivative):
	r"""An agreement to buy or sell something later, at a price fixed today.

	You don't pay for a contract, but set margin aside for it. The exchange publishes both
	amounts. Without them, a contract needs its full value, divided by your leverage. Each
	contract gains or loses with the price:

	.. math::

		\text{profit} = \text{contracts} \times \text{contract size}
		\times (\text{price} - \text{entry price})

	After its expiry, the broker closes it at its last price. You can sell futures without
	holding any, even if `short_selling` is off.

	Raises:
		ValueError: If `maintenance_margin` comes without an `initial_margin`, or is higher.

	Example:
		>>> from datetime import date
		>>> from pyquant import Future
		>>> gold = Future(
		...     symbol="GCG24",
		...     contract_size=100,  # ounces
		...     initial_margin=12_000,
		...     maintenance_margin=11_000,
		...     expiry=date(2024, 2, 27),
		... )
		>>> gold.value(quantity=1, price=2_020)
		202000.0
		>>> gold.margin_to_open(quantity=1, price=2_020, leverage=1)
		12000.0
	"""

	initial_margin: float | None = Field(default=None, gt=0)  #: what the exchange asks to open one
	maintenance_margin: float | None = Field(default=None, gt=0)  #: what it asks to keep one

	@model_validator(mode="after")
	def _check_margins(self) -> Self:
		if self.maintenance_margin is not None and (
			self.initial_margin is None or self.maintenance_margin > self.initial_margin
		):
			raise ValueError("maintenance_margin needs an initial_margin that is at least as high.")
		return self

	@property
	def is_paid_upfront(self) -> bool:
		return False

	def margin_to_open(self, quantity: float, price: float, leverage: float) -> float:
		if self.initial_margin is None:
			return super().margin_to_open(quantity, price, leverage)
		return abs(quantity) * self.initial_margin

	def margin_to_keep(self, quantity: float, price: float, leverage: float) -> float:
		if self.maintenance_margin is None:
			return super().margin_to_keep(quantity, price, leverage)
		return abs(quantity) * self.maintenance_margin

	@override
	def is_same_as(self, other: Instrument) -> bool:
		if not isinstance(other, Future):
			return False
		margins = {
			"initial_margin": self.initial_margin,
			"maintenance_margin": self.maintenance_margin,
		}
		return self == other.model_copy(update=margins)


class Option(Derivative):
	r"""The right, but not the duty, to buy or sell something at a fixed price, the strike.

	Prices are per share, so one contract costs the price times `contract_size`. At expiry
	it pays in cash how far the underlying is past the strike:

	.. math::

		\text{call} = \max(\text{price} - \text{strike},\ 0)
		\qquad
		\text{put} = \max(\text{strike} - \text{price},\ 0)

	Exercising earlier isn't possible. You can't sell options you don't hold, because their
	margin depends on the underlying.

	Example:
		>>> from datetime import date
		>>> from pyquant import Option, OptionType
		>>> call = Option(
		...     symbol="AAPL240119C190",
		...     underlying="AAPL",
		...     strike=190,
		...     option_type=OptionType.CALL,
		...     contract_size=100,
		...     expiry=date(2024, 1, 19),
		... )
		>>> call.settlement_price({"AAPL": 196})
		6.0
	"""

	underlying: str  #: symbol of what the option is on
	strike: float = Field(gt=0)  #: the fixed price
	option_type: OptionType  #: the right to buy (call) or to sell (put)

	@override
	def margin_to_open(self, quantity: float, price: float, leverage: float) -> float:
		"""Return the full price, because brokers don't lend money for options.

		Args:
			quantity: How many contracts.
			price: The price of the option, per share.
			leverage: The leverage of the account. It makes no difference here.

		Returns:
			The amount, in the currency of the option.
		"""
		return abs(self.value(quantity, price))

	@override
	def settlement_price(self, prices: Mapping[str, float]) -> float | None:
		"""Return how far the underlying is past the strike, or 0 if it isn't.

		Args:
			prices: The last price of each symbol.

		Returns:
			The value per share, or None if `prices` doesn't have the underlying.
		"""
		if self.underlying not in prices:
			return None
		gain = prices[self.underlying] - self.strike
		return max(gain if self.option_type == OptionType.CALL else -gain, 0.0)
