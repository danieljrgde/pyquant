from functools import cached_property

import pandas as pd

from pyquant.orders import Fill, Order
from pyquant.performance import metrics
from pyquant.portfolio import ClosedTrade

# Loaded on first use: altair and matplotlib come with the `plots` extra
lazy from pyquant.performance.plots.interactive import InteractivePlots
lazy from pyquant.performance.plots.static import StaticPlots


class BacktestResults:
	"""What a backtest did, and how well. `Backtest.run()` returns it.

	Ratios use the equity at the end of each day, whatever the data. `total_return` and
	`max_drawdown` use every point. A ratio is infinite if there was a gain without any
	loss or risk, and NaN if there are too few days to calculate it.

	Example:
		>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock
		>>> from sample_data import make_prices  # both are in the examples folder
		>>> from sma_crossover import SmaCrossover
		>>> aapl = Stock(symbol="AAPL")
		>>> stream = EventStream()
		>>> for row in make_prices().itertuples():
		...     stream.add(
		...         Bar(
		...             instrument=aapl,
		...             timestamp=row.Index,
		...             open=row.open,
		...             high=row.high,
		...             low=row.low,
		...             close=row.close,
		...             volume=row.volume,
		...         )
		...     )
		>>> results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
		>>> results
		BacktestResults(total_return=45.55%, sharpe_ratio=0.86, max_drawdown=-29.63%, closed_trades=7)
		>>> round(results.sharpe_ratio, 2)
		0.86
		>>> trade = results.closed_trades[0]
		>>> print(trade.opened_at.date(), trade.closed_at.date(), round(trade.pnl))
		2022-03-30 2022-11-07 5081
	"""

	def __init__(
		self,
		equity_curve: pd.Series,
		closed_trades: list[ClosedTrade],
		orders: list[Order],
		fills: list[Fill],
		*,
		realized_pnl: float,
		benchmark: pd.Series | None = None,
		periods_per_year: int = metrics.TRADING_DAYS_PER_YEAR,
		risk_free_rate: float = 0.0,
		elapsed_seconds: float = 0.0,
	) -> None:
		if periods_per_year <= 0:
			raise ValueError("periods_per_year must be positive.")

		# What happened
		self.equity_curve = equity_curve  #: what the account was worth, at each moment
		self.closed_trades = closed_trades  #: every position you closed, oldest first
		self.orders = orders  #: every order, oldest first, with its final status
		self.fills = fills  #: every fill, oldest first
		self.realized_pnl = realized_pnl  #: profit of all you sold, even if only a part
		self.elapsed_seconds = elapsed_seconds  #: how long the backtest took

		# What it's measured against
		self.benchmark = benchmark  #: the prices you compare with, or None
		self.periods_per_year = periods_per_year  #: how many days a year of trading has
		self.risk_free_rate = risk_free_rate  #: what you'd earn per year without risk

	def __repr__(self) -> str:
		return (
			f"BacktestResults("
			f"total_return={self.total_return:.2%}, "
			f"sharpe_ratio={self.sharpe_ratio:.2f}, "
			f"max_drawdown={self.max_drawdown:.2%}, "
			f"closed_trades={len(self.closed_trades)})"
		)

	def summary(self) -> dict[str, float]:
		"""Return the main metrics by name.

		Returns:
			Each metric with its value. Those against a benchmark are only there if you gave
			one.

		Example:
			>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock
			>>> from sample_data import make_prices  # both are in the examples folder
			>>> from sma_crossover import SmaCrossover
			>>> aapl = Stock(symbol="AAPL")
			>>> stream = EventStream()
			>>> for row in make_prices().itertuples():
			...     stream.add(
			...         Bar(
			...             instrument=aapl,
			...             timestamp=row.Index,
			...             open=row.open,
			...             high=row.high,
			...             low=row.low,
			...             close=row.close,
			...             volume=row.volume,
			...         )
			...     )
			>>> results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
			>>> for name, value in results.summary().items():
			...     if name in {"total_return", "sharpe_ratio", "win_rate"}:
			...         print(f"{name}: {value:.2f}")
			total_return: 0.46
			sharpe_ratio: 0.86
			win_rate: 0.71
		"""
		names = [
			"total_return",
			"cagr",
			"volatility",
			"sharpe_ratio",
			"sortino_ratio",
			"max_drawdown",
			"calmar_ratio",
			"realized_pnl",
			"win_rate",
			"profit_factor",
			"expectancy",
		]
		if self.benchmark is not None:
			names += ["beta", "alpha", "tracking_error", "information_ratio", "correlation"]
		return {name: getattr(self, name) for name in names} | {
			"closed_trades": len(self.closed_trades),
			"elapsed_seconds": self.elapsed_seconds,
		}

	# --- TABLES ---

	@cached_property
	def orders_table(self) -> pd.DataFrame:
		"""Every order, one per row."""
		return pd.DataFrame([o.to_dict() for o in self.orders], columns=Order.column_names())

	@cached_property
	def fills_table(self) -> pd.DataFrame:
		"""Every fill, one per row."""
		return pd.DataFrame([f.to_dict() for f in self.fills], columns=Fill.column_names())

	@cached_property
	def trades_table(self) -> pd.DataFrame:
		"""Your closed trades, one per row."""
		return pd.DataFrame(
			[t.to_dict() for t in self.closed_trades], columns=ClosedTrade.column_names()
		)

	# --- PLOTS ---

	@cached_property
	def interactive_plots(self) -> InteractivePlots:
		"""Plots you can zoom and hover over (needs the `plots` extra)."""
		return InteractivePlots(self)

	@cached_property
	def static_plots(self) -> StaticPlots:
		"""Plots as plain images (needs the `plots` extra)."""
		return StaticPlots(self)

	# --- DAILY VALUES ---

	@cached_property
	def daily_equity(self) -> pd.Series:
		"""Equity at the end of each day."""
		return metrics.to_daily(self.equity_curve)

	@cached_property
	def daily_returns(self) -> pd.Series:
		"""Gain or loss of each day, as a fraction."""
		return self.daily_equity.pct_change().dropna()

	@cached_property
	def benchmark_returns(self) -> pd.Series:
		"""Daily returns of the benchmark.

		Raises:
			ValueError: If you gave no benchmark.
		"""
		if self.benchmark is None:
			raise ValueError("No benchmark provided. Pass benchmark= to Backtest.run().")
		return metrics.to_daily(self.benchmark).pct_change().dropna()

	# --- RETURN AND RISK ---

	@cached_property
	def total_return(self) -> float:
		"""Gain or loss from start to end. 0.12 is 12%."""
		return metrics.total_return(self.equity_curve)

	@cached_property
	def cagr(self) -> float:
		"""Compound annual growth rate, the steady yearly growth with the same end result."""
		return metrics.cagr(self.daily_equity, periods_per_year=self.periods_per_year)

	@cached_property
	def volatility(self) -> float:
		"""How much daily returns vary, per year."""
		return metrics.volatility(self.daily_returns, periods_per_year=self.periods_per_year)

	@cached_property
	def max_drawdown(self) -> float:
		"""The worst fall from a peak. -0.2 is a loss of 20%."""
		return metrics.max_drawdown(self.equity_curve)

	@cached_property
	def sharpe_ratio(self) -> float:
		"""Yearly return above the risk-free rate, per unit of volatility."""
		return metrics.sharpe_ratio(
			self.daily_returns,
			risk_free_rate=self.risk_free_rate,
			periods_per_year=self.periods_per_year,
		)

	@cached_property
	def sortino_ratio(self) -> float:
		"""Like the Sharpe ratio, but only bad days count as risk."""
		return metrics.sortino_ratio(
			self.daily_returns,
			risk_free_rate=self.risk_free_rate,
			periods_per_year=self.periods_per_year,
		)

	@cached_property
	def calmar_ratio(self) -> float:
		"""Yearly growth per unit of the worst drawdown."""
		return metrics.calmar_ratio(self.cagr, self.max_drawdown)

	@cached_property
	def sharpe_tstat(self) -> float:
		"""How many standard errors the Sharpe ratio is above 0. Above 2 is rarely luck."""
		return metrics.sharpe_tstat(
			self.daily_returns,
			risk_free_rate=self.risk_free_rate,
			periods_per_year=self.periods_per_year,
		)

	@cached_property
	def sharpe_pvalue(self) -> float:
		"""Chance of a Sharpe ratio this high by luck (needs the `stats` extra)."""
		return metrics.sharpe_pvalue(
			self.daily_returns,
			risk_free_rate=self.risk_free_rate,
			periods_per_year=self.periods_per_year,
		)

	# --- TRADES ---

	@cached_property
	def win_rate(self) -> float:
		"""Fraction of closed trades with a profit."""
		return metrics.win_rate(self._pnls)

	@cached_property
	def profit_factor(self) -> float:
		"""Money won by the winners per unit lost by the losers."""
		return metrics.profit_factor(self._pnls)

	@cached_property
	def expectancy(self) -> float:
		"""Average profit or loss of a closed trade."""
		return metrics.expectancy(self._pnls)

	@cached_property
	def _pnls(self) -> list[float]:
		return [trade.pnl for trade in self.closed_trades]

	# --- AGAINST THE BENCHMARK ---

	@cached_property
	def beta(self) -> float:
		"""How much the strategy moves when the benchmark moves by 1."""
		return metrics.beta(self.daily_returns, self.benchmark_returns)

	@cached_property
	def alpha(self) -> float:
		"""Yearly return above what beta explains (Jensen's alpha)."""
		return metrics.alpha(
			self.daily_returns,
			self.benchmark_returns,
			risk_free_rate=self.risk_free_rate,
			periods_per_year=self.periods_per_year,
		)

	@cached_property
	def tracking_error(self) -> float:
		"""Yearly volatility of the difference to the benchmark."""
		return metrics.tracking_error(
			self.daily_returns, self.benchmark_returns, periods_per_year=self.periods_per_year
		)

	@cached_property
	def information_ratio(self) -> float:
		"""Yearly return above the benchmark, per unit of tracking error."""
		return metrics.information_ratio(
			self.daily_returns, self.benchmark_returns, periods_per_year=self.periods_per_year
		)

	@cached_property
	def correlation(self) -> float:
		"""How closely it follows the benchmark, from -1 to 1."""
		return metrics.correlation(self.daily_returns, self.benchmark_returns)

	# --- OVER TIME ---

	def rolling(self, window: int) -> RollingMetrics:
		"""Return the same metrics for the last days, at each day.

		Args:
			window: How many days each value looks back. 63 is about three months.

		Returns:
			Metrics with one value per day.
		"""
		return RollingMetrics(self, window)


class RollingMetrics:
	"""Metrics over a moving window of days. Empty (NaN) until the first window is full.

	You get it from `BacktestResults.rolling()`.

	Example:
		>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock
		>>> from sample_data import make_prices  # both are in the examples folder
		>>> from sma_crossover import SmaCrossover
		>>> aapl = Stock(symbol="AAPL")
		>>> stream = EventStream()
		>>> for row in make_prices().itertuples():
		...     stream.add(
		...         Bar(
		...             instrument=aapl,
		...             timestamp=row.Index,
		...             open=row.open,
		...             high=row.high,
		...             low=row.low,
		...             close=row.close,
		...             volume=row.volume,
		...         )
		...     )
		>>> results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
		>>> quarterly = results.rolling(63)
		>>> print(f"{quarterly.sharpe_ratio.iloc[-1]:.2f}")
		-0.59
	"""

	def __init__(self, results: BacktestResults, window: int) -> None:
		self._results = results
		self.window = window  #: how many days each value looks back

	@cached_property
	def volatility(self) -> pd.Series:
		"""How much daily returns varied in the window, per year."""
		return metrics.rolling_volatility(
			self._results.daily_returns,
			self.window,
			periods_per_year=self._results.periods_per_year,
		)

	@cached_property
	def max_drawdown(self) -> pd.Series:
		"""The worst fall from a peak within the window."""
		return metrics.rolling_max_drawdown(self._results.daily_equity, self.window)

	@cached_property
	def sharpe_ratio(self) -> pd.Series:
		"""Yearly return above the risk-free rate in the window, per unit of volatility."""
		return metrics.rolling_sharpe_ratio(
			self._results.daily_returns,
			self.window,
			risk_free_rate=self._results.risk_free_rate,
			periods_per_year=self._results.periods_per_year,
		)

	@cached_property
	def beta(self) -> pd.Series:
		"""How much the strategy moved with the benchmark in the window."""
		return metrics.rolling_beta(
			self._results.daily_returns, self._results.benchmark_returns, self.window
		)

	@cached_property
	def information_ratio(self) -> pd.Series:
		"""Yearly return above the benchmark in the window, per unit of tracking error."""
		active = metrics.active_returns(
			self._results.daily_returns, self._results.benchmark_returns
		)
		return metrics.rolling_sharpe_ratio(
			active,
			self.window,
			risk_free_rate=0.0,
			periods_per_year=self._results.periods_per_year,
		)
