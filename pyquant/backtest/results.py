from functools import cached_property

import pandas as pd

from pyquant.core.fill import Fill
from pyquant.core.order import Order
from pyquant.core.trade import Trade
from pyquant.utils import metrics as mt
from pyquant.utils.plots.iplot import (
	iplot_cumulative_returns,
	iplot_dashboard,
	iplot_drawdown,
	iplot_equity,
	iplot_returns,
	iplot_trades,
)
from pyquant.utils.plots.plot import (
	plot_dashboard,
	plot_drawdown,
	plot_equity,
	plot_returns,
	plot_trades,
)

# -------------------------------- #
# --- PLOTS ---------------------- #
# -------------------------------- #


class StaticPlots:
	"""Static matplotlib plots for a backtest result."""

	def __init__(self, results):
		self._r = results

	def equity(self) -> None:
		plot_equity(self._r.equity_curve)

	def drawdown(self) -> None:
		plot_drawdown(self._r.equity_curve)

	def returns(self) -> None:
		plot_returns(self._r.equity_curve)

	def trades(self) -> None:
		plot_trades(self._r.closed_pnls)

	def dashboard(self) -> None:
		plot_dashboard(self._r)


class InteractivePlots:
	"""Interactive Altair plots for a backtest result."""

	def __init__(self, results):
		self._r = results

	def equity(self) -> None:
		iplot_equity(self._r.equity_curve).show()

	def cumulative_returns(self) -> None:
		iplot_cumulative_returns(
			self._r.equity_curve, benchmark=self._r.benchmark
		).show()

	def drawdown(self) -> None:
		iplot_drawdown(self._r.equity_curve).show()

	def returns(self) -> None:
		iplot_returns(self._r.equity_curve).show()

	def trades(self) -> None:
		chart = iplot_trades(self._r.closed_pnls)
		if chart is not None:
			chart.show()

	def dashboard(self) -> None:
		iplot_dashboard(self._r).show()


# -------------------------------- #
# --- RESULTS -------------------- #
# -------------------------------- #


class BacktestResults:
	"""Returned by Backtest.run(). Metrics, DataFrames, and plot helpers."""

	def __init__(
		self,
		equity_curve: pd.Series,
		closed_pnls: list[tuple[str, float]],
		orders: list[Order],
		trades: list[Trade],
		fills: list[Fill],
		benchmark: pd.Series | None = None,
		elapsed_seconds: float = 0.0,
	):
		# Data
		self.equity_curve = equity_curve
		self.closed_pnls = closed_pnls
		self.orders = orders
		self.trades = trades
		self.fills = fills
		self.benchmark = benchmark
		self.elapsed_seconds = elapsed_seconds

		# Plot helpers
		self.plot = StaticPlots(self)
		self.iplot = InteractivePlots(self)

	def __repr__(self) -> str:
		return (
			f"BacktestResults("
			f"total_return={self.total_return:.2%}, "
			f"sharpe={self.sharpe_ratio():.2f}, "
			f"max_dd={self.max_drawdown:.2%}, "
			f"trades={self.closed_trades})"
		)

	# --- INTERNAL ------------------- #

	@cached_property
	def returns(self) -> pd.Series:
		return self.equity_curve.pct_change().dropna()

	@cached_property
	def benchmark_returns(self) -> pd.Series | None:
		if self.benchmark is None:
			return None
		return self.benchmark.pct_change().dropna()

	@cached_property
	def _pnls(self) -> list[float]:
		return [p for _, p in self.closed_pnls]

	# --- DATAFRAMES ----------------- #

	@cached_property
	def df_orders(self) -> pd.DataFrame:
		return pd.DataFrame([o.to_dict() for o in self.orders])

	@cached_property
	def df_trades(self) -> pd.DataFrame:
		return pd.DataFrame([t.to_dict() for t in self.trades])

	@cached_property
	def df_fills(self) -> pd.DataFrame:
		return pd.DataFrame([f.to_dict() for f in self.fills])

	@cached_property
	def df_equity(self) -> pd.DataFrame:
		return self.equity_curve.rename("equity").to_frame()

	# --- RETURN METRICS ------------- #

	@cached_property
	def total_return(self) -> float:
		return mt.total_return(self.equity_curve)

	def cagr(self, periods_per_year: int = 252) -> float:
		return mt.cagr(self.equity_curve, p=periods_per_year)

	def volatility(self, periods_per_year: int = 252) -> float:
		return mt.volatility(self.returns, p=periods_per_year)

	def sharpe_ratio(
		self, risk_free: float = 0.0, periods_per_year: int = 252
	) -> float:
		return mt.sharpe(self.returns, rf=risk_free, p=periods_per_year)

	def sortino_ratio(
		self, risk_free: float = 0.0, periods_per_year: int = 252
	) -> float:
		return mt.sortino(self.returns, rf=risk_free, p=periods_per_year)

	# --- DRAWDOWN METRICS ----------- #

	@cached_property
	def max_drawdown(self) -> float:
		return mt.max_drawdown(self.equity_curve)

	def calmar_ratio(self, periods_per_year: int = 252) -> float:
		return mt.calmar(self.equity_curve, p=periods_per_year)

	# --- TRADE METRICS -------------- #

	@cached_property
	def realized_pnl(self) -> float:
		return sum(self._pnls)

	@cached_property
	def win_rate(self) -> float:
		return mt.win_rate(self._pnls)

	@cached_property
	def profit_factor(self) -> float:
		return mt.profit_factor(self._pnls)

	@cached_property
	def expectancy(self) -> float:
		return mt.expectancy(self._pnls)

	@cached_property
	def closed_trades(self) -> int:
		return len(self.closed_pnls)

	# --- BENCHMARK METRICS ---------- #

	def _require_benchmark(self) -> None:
		if self.benchmark is None:
			raise ValueError(
				"No benchmark provided. Pass benchmark= to Backtest.run()."
			)

	def beta(self) -> float:
		self._require_benchmark()
		return mt.beta(self.returns, self.benchmark_returns)

	def alpha(self, risk_free: float = 0.0, periods_per_year: int = 252) -> float:
		self._require_benchmark()
		return mt.alpha(
			self.returns, self.benchmark_returns, rf=risk_free, p=periods_per_year
		)

	def tracking_error(self, periods_per_year: int = 252) -> float:
		self._require_benchmark()
		return mt.tracking_error(
			self.returns, self.benchmark_returns, p=periods_per_year
		)

	def information_ratio(self, periods_per_year: int = 252) -> float:
		self._require_benchmark()
		return mt.information_ratio(
			self.returns, self.benchmark_returns, p=periods_per_year
		)

	def correlation(self) -> float:
		self._require_benchmark()
		return mt.correlation(self.returns, self.benchmark_returns)

	# --- ROLLING METRICS ------------ #

	def rolling_sharpe(self, window: int = 252, risk_free: float = 0.0) -> pd.Series:
		return mt.rolling_sharpe(self.returns, window=window, rf=risk_free)

	def rolling_volatility(self, window: int = 252) -> pd.Series:
		return mt.rolling_volatility(self.returns, window=window)

	def rolling_drawdown(self, window: int = 252) -> pd.Series:
		return mt.rolling_drawdown(self.equity_curve, window=window)

	def rolling_beta(self, window: int = 252) -> pd.Series:
		self._require_benchmark()
		return mt.rolling_beta(self.returns, self.benchmark_returns, window=window)

	def rolling_information_ratio(self, window: int = 252) -> pd.Series:
		self._require_benchmark()
		return mt.rolling_information_ratio(
			self.returns, self.benchmark_returns, window=window
		)

	# --- STATISTICS ----------------- #

	def sharpe_tstat(self, risk_free: float = 0.0) -> float:
		return mt.sharpe_tstat(self.returns, rf=risk_free)

	def sharpe_pvalue(self, risk_free: float = 0.0) -> float:
		return mt.sharpe_pvalue(self.returns, rf=risk_free)

	def returns_tstat(self) -> float:
		return mt.returns_tstat(self.returns)

	def returns_pvalue(self) -> float:
		return mt.returns_pvalue(self.returns)

	# --- SUMMARY -------------------- #

	def summary(self) -> dict:
		"""Return all scalar metrics with default parameters."""
		result = {
			"total_return": self.total_return,
			"cagr": self.cagr(),
			"volatility": self.volatility(),
			"sharpe_ratio": self.sharpe_ratio(),
			"sortino_ratio": self.sortino_ratio(),
			"max_drawdown": self.max_drawdown,
			"calmar_ratio": self.calmar_ratio(),
			"realized_pnl": self.realized_pnl,
			"win_rate": self.win_rate,
			"profit_factor": self.profit_factor,
			"expectancy": self.expectancy,
			"closed_trades": self.closed_trades,
			"elapsed_seconds": self.elapsed_seconds,
		}
		if self.benchmark is not None:
			result.update(
				{
					"beta": self.beta(),
					"alpha": self.alpha(),
					"tracking_error": self.tracking_error(),
					"information_ratio": self.information_ratio(),
					"correlation": self.correlation(),
				}
			)
		return result
