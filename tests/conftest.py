import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.broker.commission import FixedCommission
from pyquant.broker.fill_policy import OHLCVFillPolicy
from pyquant.broker.slippage import FixedSlippage
from pyquant.broker.spread import FixedSpread
from pyquant.core.currency import Currency
from pyquant.core.instrument import Stock
from pyquant.event.event import OHLCV
from pyquant.portfolio.portfolio import Portfolio


@pytest.fixture
def usd() -> Currency:
	return Currency.USD


@pytest.fixture
def aapl() -> Stock:
	return Stock(symbol="AAPL", currency=Currency.USD)


@pytest.fixture
def portfolio() -> Portfolio:
	return Portfolio(balances={Currency.USD: 10_000.0})


@pytest.fixture
def broker(portfolio: Portfolio) -> Broker:
	"""Zero-cost broker: no spread, no slippage, no commission."""
	return Broker(
		fill_policy=OHLCVFillPolicy(
			spread=FixedSpread(spread_pct=0.0),
			slippage=FixedSlippage(slippage_pct=0.0),
		),
		commissions=[FixedCommission(buy_fixed=0.0, sell_fixed=0.0)],
		portfolio=portfolio,
	)


@pytest.fixture
def make_bar(aapl: Stock):
	"""Factory fixture: returns a function that builds an OHLCV bar for AAPL."""

	def _make(
		ts: Timestamp,
		open: float = 100.0,
		high: float = 105.0,
		low: float = 95.0,
		close: float = 102.0,
		volume: float = 1_000_000.0,
		instrument: Stock = aapl,
	) -> OHLCV:
		return OHLCV(
			instrument=instrument,
			timestamp=ts,
			open=open,
			high=high,
			low=low,
			close=close,
			volume=volume,
		)

	return _make
