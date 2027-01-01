"""Everything that can happen in a stream, apart from prices."""

from enum import Enum

from pydantic import Field

from pyquant.market.instrument import Currency
from pyquant.model import Model, Timestamp


class Event(Model):
	"""Something that happens at one moment. A stream is a series of events in time order.

	Subclass it for data of your own, such as news. Your strategy gets it in the method named
	after it: `News` arrives in `on_news()`.

	Example:
		>>> from pyquant import Event
		>>> class Earnings(Event):
		...     symbol: str
		...     surprise: float  # how much better than expected
		>>> Earnings(timestamp="2024-04-25 16:05", symbol="AAPL", surprise=0.08).surprise
		0.08
	"""

	timestamp: Timestamp  #: when it happens, or for a bar, when you know it


class Timer(Event):
	"""Tells the strategy that a chosen moment has come, such as a rebalancing time.

	It runs after all market data with the same timestamp, and calls `Strategy.on_timer()`.

	Example:
		One for every Friday of a month:

		>>> import pandas as pd
		>>> from pyquant import Timer
		>>> fridays = pd.date_range("2024-03-01", "2024-03-31", freq="W-FRI")
		>>> timers = [Timer(timestamp=friday) for friday in fridays]
		>>> len(timers)
		5
	"""


class Session(Enum):
	"""The part of the trading day a symbol is in."""

	PRE_MARKET = "PRE_MARKET"  #: before the opening, 4:00 to 9:30 for US stocks
	REGULAR = "REGULAR"  #: the normal hours, 9:30 to 16:00 for US stocks
	POST_MARKET = "POST_MARKET"  #: after the close, 16:00 to 20:00 for US stocks
	CLOSED = "CLOSED"  #: no trading


class SessionChange(Event):
	"""A symbol enters another trading session.

	A strategy only sees market data from the sessions in its `tradeable_sessions`.

	Example:
		>>> from pyquant import Session, SessionChange
		>>> opening = SessionChange(
		...     timestamp="2024-01-02 09:30", symbol="AAPL", session=Session.REGULAR
		... )
	"""

	symbol: str  #: what the change is about
	session: Session  #: the session that starts


class Split(Event):
	"""A stock split. It adjusts your position, your open orders and your recent bars.

	Only add splits if your prices aren't adjusted for them already. Most are.

	Example:
		Two new shares for each old one:

		>>> from pyquant import Split
		>>> split = Split(timestamp="2024-06-10", symbol="AAPL", ratio=2)
	"""

	symbol: str  #: the stock that is split
	#: new shares per old share, so 2.0 doubles them and halves the price
	ratio: float = Field(gt=0)


class Dividend(Event):
	"""A cash dividend. You get it for shares you hold, and pay it for shares you sold short.

	Only add dividends if your prices aren't adjusted for them already. Otherwise they count
	twice.

	Example:
		>>> from pyquant import Dividend
		>>> dividend = Dividend(timestamp="2024-05-10", symbol="AAPL", amount_per_share=0.25)
	"""

	symbol: str  #: the stock that pays it
	amount_per_share: float  #: in the currency of the instrument


class FXRate(Event):
	"""An exchange rate, for accounts with several currencies.

	It's quoted as usual: EUR/USD at 1.10 has the base EUR, the quote USD and the rate 1.10.
	Rates that don't involve the account's base currency change nothing.

	Example:
		One euro costs 1.10 dollars:

		>>> from pyquant import Currency, FXRate
		>>> rate = FXRate(
		...     timestamp="2024-01-02", base=Currency.EUR, quote=Currency.USD, rate=1.10
		... )
	"""

	base: Currency  #: the currency that is priced
	quote: Currency  #: the currency of the price
	rate: float = Field(gt=0)  #: how much of `quote` one unit of `base` costs
