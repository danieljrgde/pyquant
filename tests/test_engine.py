import pandas as pd
import pytest
from pandas import Timestamp

from pyquant.backtest.engine import Backtest
from pyquant.broker.broker import Broker
from pyquant.broker.commission import FixedCommission
from pyquant.broker.fill_policy import OHLCVFillPolicy
from pyquant.broker.slippage import FixedSlippage
from pyquant.broker.spread import FixedSpread
from pyquant.core.currency import Currency
from pyquant.core.instrument import Stock
from pyquant.core.order import MarketOrder, Order, OrderSide
from pyquant.event.event import OHLCV, MarketEvent
from pyquant.portfolio.portfolio import Portfolio
from pyquant.strategy.strategy import Strategy

# -------------------------------- #
# --- HELPERS -------------------- #
# -------------------------------- #


def make_bars(
	symbol: str,
	closes: list[float],
	start: str = "2024-01-02",
) -> list[OHLCV]:
	instrument = Stock(symbol=symbol, currency=Currency.USD)
	dates = pd.bdate_range(start=start, periods=len(closes))
	return [
		OHLCV(
			instrument=instrument,
			timestamp=Timestamp(d),
			open=c,
			high=c * 1.01,
			low=c * 0.99,
			close=c,
			volume=1_000_000.0,
		)
		for d, c in zip(dates, closes, strict=False)
	]


def zero_cost_setup(initial_cash: float = 10_000.0) -> tuple[Portfolio, Broker]:
	portfolio = Portfolio(balances={Currency.USD: initial_cash})
	broker = Broker(
		fill_policy=OHLCVFillPolicy(
			spread=FixedSpread(spread_pct=0.0),
			slippage=FixedSlippage(slippage_pct=0.0),
		),
		commissions=[FixedCommission(buy_fixed=0.0, sell_fixed=0.0)],
		portfolio=portfolio,
	)
	return portfolio, broker


# -------------------------------- #
# --- STRATEGIES ----------------- #
# -------------------------------- #


class BuyAndHold(Strategy):
	"""Buys the full position on the first bar and holds."""

	def __init__(self, symbol: str) -> None:
		self.symbol = symbol
		self._invested = False

	def on_timestamp(
		self,
		ts: Timestamp,
		prices: dict[str, MarketEvent],
		portfolio: Portfolio,
		broker: Broker,
		sessions: dict,
	) -> list[Order]:
		if self._invested or self.symbol not in prices:
			return []
		event = prices[self.symbol]
		# Size at 99% of cash so the order survives settlement at the next
		# bar's price, which may be slightly higher than the signal price.
		qty = int(portfolio.cash * 0.99 // event.last_price)
		self._invested = True
		return [
			MarketOrder(
				instrument=event.instrument,
				side=OrderSide.BUY,
				quantity=float(qty),
				timestamp=ts,
			)
		]


class DoNothing(Strategy):
	"""Never places any orders."""

	def on_timestamp(self, ts, prices, portfolio, broker, sessions) -> list[Order]:
		return []


# -------------------------------- #
# --- TESTS ---------------------- #
# -------------------------------- #


def test_equity_curve_length_matches_bars() -> None:
	bars = make_bars("AAPL", closes=[100.0 + i for i in range(20)])
	portfolio, broker = zero_cost_setup()
	results = Backtest(DoNothing(), portfolio, broker).run(iter(bars))
	assert len(results.equity_curve) == 20


def test_buy_and_hold_positive_return_on_uptrend() -> None:
	closes = [100.0 * (1.001**i) for i in range(252)]
	bars = make_bars("AAPL", closes=closes)
	portfolio, broker = zero_cost_setup()
	results = Backtest(BuyAndHold("AAPL"), portfolio, broker).run(iter(bars))
	assert results.total_return > 0


def test_do_nothing_equity_stays_flat() -> None:
	bars = make_bars("AAPL", closes=[100.0 + i for i in range(10)])
	portfolio, broker = zero_cost_setup(initial_cash=5_000.0)
	results = Backtest(DoNothing(), portfolio, broker).run(iter(bars))
	assert results.total_return == pytest.approx(0.0)


def test_buy_and_hold_one_trade() -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0, 110.0])
	portfolio, broker = zero_cost_setup()
	results = Backtest(BuyAndHold("AAPL"), portfolio, broker).run(iter(bars))
	assert results.closed_trades == 0  # position never closed → no closed P&L


def test_results_repr_contains_key_metrics() -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0, 110.0])
	portfolio, broker = zero_cost_setup()
	results = Backtest(BuyAndHold("AAPL"), portfolio, broker).run(iter(bars))
	r = repr(results)
	assert "total_return" in r
	assert "sharpe" in r
	assert "max_dd" in r


def test_summary_contains_expected_keys() -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0])
	portfolio, broker = zero_cost_setup()
	results = Backtest(DoNothing(), portfolio, broker).run(iter(bars))
	summary = results.summary()
	for key in (
		"total_return",
		"sharpe_ratio",
		"max_drawdown",
		"win_rate",
		"closed_trades",
	):
		assert key in summary


def test_elapsed_seconds_is_positive() -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0])
	portfolio, broker = zero_cost_setup()
	results = Backtest(DoNothing(), portfolio, broker).run(iter(bars))
	assert results.elapsed_seconds > 0


def test_benchmark_metrics_available_when_benchmark_passed() -> None:
	closes = [100.0 + i for i in range(50)]
	bars = make_bars("AAPL", closes=closes)
	benchmark = pd.Series(
		closes,
		index=pd.DatetimeIndex(pd.bdate_range(start="2024-01-02", periods=50)),
	)
	portfolio, broker = zero_cost_setup()
	results = Backtest(DoNothing(), portfolio, broker).run(
		iter(bars), benchmark=benchmark
	)
	# Should not raise
	_ = results.beta()
	_ = results.alpha()
	_ = results.information_ratio()


def test_on_start_and_on_end_called() -> None:
	calls: list[str] = []

	class TrackedStrategy(Strategy):
		def on_start(self) -> None:
			calls.append("start")

		def on_end(self) -> None:
			calls.append("end")

		def on_timestamp(self, ts, prices, portfolio, broker, sessions) -> list[Order]:
			return []

	bars = make_bars("AAPL", closes=[100.0])
	portfolio, broker = zero_cost_setup()
	Backtest(TrackedStrategy(), portfolio, broker).run(iter(bars))
	assert calls == ["start", "end"]
