import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.ticker import MaxNLocator, PercentFormatter

from pyquant.performance.metrics import drawdown
from pyquant.performance.results import BacktestResults
from pyquant.portfolio import ClosedTrade


def plot_equity(equity_curve: pd.Series) -> None:
	"""Show what the account was worth over time.

	Args:
		equity_curve: The equity, indexed by date.
	"""
	_, ax = plt.subplots(figsize=(12, 5))
	_draw_equity(ax, equity_curve)
	_show()


def plot_drawdown(equity_curve: pd.Series) -> None:
	"""Show how far the equity was below its last peak.

	Args:
		equity_curve: The equity, indexed by date.
	"""
	_, ax = plt.subplots(figsize=(12, 4))
	_draw_drawdown(ax, equity_curve)
	_show()


def plot_returns(equity_curve: pd.Series) -> None:
	"""Show how often returns of each size came up.

	Args:
		equity_curve: The equity, indexed by date.
	"""
	_, ax = plt.subplots(figsize=(8, 5))
	returns = equity_curve.pct_change().dropna()
	_draw_histogram(ax, returns, "Return Distribution", "Return")
	ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
	_show()


def plot_trades(closed_trades: list[ClosedTrade]) -> None:
	"""Show how often closed trades won or lost how much. Does nothing without trades.

	Args:
		closed_trades: The trades, such as `results.closed_trades`.
	"""
	if not closed_trades:
		return
	_, ax = plt.subplots(figsize=(8, 5))
	pnls = [trade.pnl for trade in closed_trades]
	_draw_histogram(ax, pnls, "Trade P&L Distribution", "P&L")
	_show()


def plot_dashboard(results: BacktestResults) -> None:
	"""Show equity, drawdown and returns in one figure.

	Args:
		results: What to show.
	"""
	fig = plt.figure(figsize=(14, 10))
	grid = fig.add_gridspec(2, 2, hspace=0.4, wspace=0.35)
	equity = results.equity_curve
	_draw_equity(fig.add_subplot(grid[0, :]), equity)
	_draw_drawdown(fig.add_subplot(grid[1, 0]), equity)
	ax = fig.add_subplot(grid[1, 1])
	_draw_histogram(ax, equity.pct_change().dropna(), "Return Distribution", "Return")
	ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
	plt.show()


class StaticPlots:
	"""Plots as plain images, for reports and papers. They need the `plots` extra.

	You get them from `BacktestResults.static_plots`. They open in a window, or below the
	cell of a notebook.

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
		>>> results.static_plots.equity()
	"""

	def __init__(self, results: BacktestResults) -> None:
		self._results = results

	def equity(self) -> None:
		"""What the account was worth over time."""
		plot_equity(self._results.equity_curve)

	def drawdown(self) -> None:
		"""How far the equity was below its last peak. The deeper the red, the worse."""
		plot_drawdown(self._results.equity_curve)

	def returns(self) -> None:
		"""How often returns of each size came up. Far left are the worst days."""
		plot_returns(self._results.equity_curve)

	def trades(self) -> None:
		"""How often closed trades won or lost how much. Shows nothing without trades."""
		plot_trades(self._results.closed_trades)

	def dashboard(self) -> None:
		"""Equity, drawdown and returns in one figure."""
		plot_dashboard(self._results)


def _draw_equity(ax: Axes, equity_curve: pd.Series) -> None:
	equity_curve.plot(ax=ax, color="steelblue", linewidth=1.5)
	_label(ax, "Equity Curve", ylabel="Portfolio Value")


def _draw_drawdown(ax: Axes, equity_curve: pd.Series) -> None:
	declines = drawdown(equity_curve)
	declines.plot.area(ax=ax, stacked=False, color="crimson", alpha=0.6, linewidth=0.8)
	ax.set_ylim(min(declines.min() * 1.05, -0.01), 0)  # keeps a flat curve readable
	ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
	_label(ax, "Drawdown", ylabel="Drawdown")


def _draw_histogram(ax: Axes, values: pd.Series | list[float], title: str, xlabel: str) -> None:
	ax.hist(values, bins=50, color="steelblue", edgecolor="white", linewidth=0.3)
	ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
	ax.yaxis.set_major_locator(MaxNLocator(integer=True))
	ax.set_xlabel(xlabel)
	_label(ax, title, ylabel="Frequency")


def _label(ax: Axes, title: str, ylabel: str) -> None:
	ax.set_title(title)
	ax.set_ylabel(ylabel)
	ax.grid(True, alpha=0.3)


def _show() -> None:
	plt.tight_layout()
	plt.show()
