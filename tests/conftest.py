from collections.abc import Callable, Mapping, Sequence

import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.broker.commission import Commission
from pyquant.exchange.costs import FixedSlippage, FixedSpread
from pyquant.exchange.fill_models import BarFillModel, FillModel
from pyquant.market.instrument import Currency, Stock
from pyquant.market.order_book import BookSnapshot
from pyquant.market.prices import Bar
from pyquant.portfolio import Portfolio


@pytest.fixture
def usd() -> Currency:
	return Currency.USD


@pytest.fixture
def aapl() -> Stock:
	return Stock(symbol="AAPL", currency=Currency.USD)


@pytest.fixture
def make_broker():
	"""Factory fixture: a broker with 10,000 USD that charges and slips nothing."""

	def _make(
		*,
		cash: float | Mapping[Currency, float] = 10_000.0,
		fill_model: FillModel | None = None,
		commission: Commission | Sequence[Commission] = (),
		leverage: float = 1.0,
	) -> Broker:
		return Broker(
			cash,
			commission=commission,
			leverage=leverage,
			fill_model=fill_model or BarFillModel(FixedSpread(0.0), FixedSlippage(0.0)),
		)

	return _make


@pytest.fixture
def broker(make_broker: Callable[..., Broker]) -> Broker:
	return make_broker()


@pytest.fixture
def portfolio(broker: Broker) -> Portfolio:
	return broker.portfolio


@pytest.fixture
def make_bar(aapl: Stock):
	"""Factory fixture: returns a function that builds a bar for AAPL."""

	def _make(ts: Timestamp, **fields: object) -> Bar:
		defaults = {"open": 100.0, "high": 105.0, "low": 95.0, "close": 102.0}
		return Bar.model_validate(
			{"instrument": aapl, "timestamp": ts, "volume": 1_000_000.0, **defaults, **fields}
		)

	return _make


@pytest.fixture
def make_book(aapl: Stock):
	"""Factory fixture: an AAPL order book with one level, 99 bid and 100 ask."""

	def _make(ts: Timestamp, *, size: float) -> BookSnapshot:
		return BookSnapshot.model_validate(
			{"instrument": aapl, "timestamp": ts, "bids": [(99.0, size)], "asks": [(100.0, size)]}
		)

	return _make
