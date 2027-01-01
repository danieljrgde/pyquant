"""One figure per metric, with the same name. Most show made-up returns that make the idea clear."""

from functools import cache

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.ticker import PercentFormatter
from price_stream import make_stream
from sample_data import make_prices
from scipy.stats import t as t_distribution
from sma_crossover import SmaCrossover
from style import BLUE, GREEN, MUTED, ORANGE, RED

from pyquant import Backtest, BacktestResults, Broker
from pyquant.performance import metrics

DAYS = pd.bdate_range("2023-01-02", periods=252)
PNLS = [120.0, -50.0, 80.0, -40.0, 150.0, 60.0, -90.0, 40.0]


@cache
def _run() -> BacktestResults:
	return Backtest(SmaCrossover(), Broker(cash=10_000)).run(
		make_stream(AAPL=make_prices()), benchmark=make_prices()["close"]
	)


def _make_returns(seed: int, *, yearly_return: float, volatility: float) -> pd.Series:
	"""Random daily returns of a year, with exactly this mean and volatility."""
	noise = np.random.default_rng(seed).normal(size=len(DAYS))
	noise = (noise - noise.mean()) / noise.std(ddof=1)
	return pd.Series(yearly_return / 252 + noise * volatility / 252**0.5, index=DAYS)


def _start(width: float = 7.5, height: float = 3.2) -> Axes:
	_, ax = plt.subplots(figsize=(width, height))
	return ax


def _grow(returns: pd.Series) -> pd.Series:
	return (1 + returns).cumprod() - 1


def _in_percent(ax: Axes, axis: str = "y") -> None:
	getattr(ax, f"{axis}axis").set_major_formatter(PercentFormatter(xmax=1))


# --- RETURN AND RISK ---


def total_return() -> None:
	ax = _start()
	equity = _run().daily_equity
	ax.plot(equity.index, equity, color=BLUE)
	first, last = equity.iloc[0], equity.iloc[-1]
	ax.axhline(first, color=MUTED, linewidth=0.8, linestyle="--")
	ax.annotate(
		"", (equity.index[-1], last), (equity.index[-1], first), arrowprops={"arrowstyle": "<->"}
	)
	ax.annotate(
		f"{metrics.total_return(equity):+.0%} ",
		(equity.index[-1], (first + last) / 2),
		ha="right",
		fontweight="bold",
	)
	ax.set_title("Only the first and the last value count")


def cagr() -> None:
	ax = _start()
	equity = _run().daily_equity
	growth = metrics.cagr(equity, periods_per_year=252)
	years = np.arange(len(equity)) / 252
	ax.plot(equity.index, equity, color=BLUE, label="Equity")
	steady = equity.iloc[0] * (1 + growth) ** years
	ax.plot(equity.index, steady, color=ORANGE, label=f"Steady growth of {growth:.1%} per year")
	ax.set_title("CAGR: the steady growth with the same end")
	ax.legend(loc="lower right")


def volatility() -> None:
	_, axes = plt.subplots(1, 2, figsize=(7.5, 3.2), sharey=True)
	for ax, size, name in zip(axes, (0.10, 0.35), ("Calm", "Wild"), strict=True):
		returns = _make_returns(3, yearly_return=0.1, volatility=size)
		ax.bar(DAYS, returns, color=BLUE, width=1.6)
		ax.set_title(f"{name}: volatility of {size:.0%}")
		ax.tick_params(axis="x", rotation=30)
		_in_percent(ax)
	axes[0].set_ylabel("Return of each day")


def drawdown() -> None:
	_, (top, bottom) = plt.subplots(2, 1, figsize=(7.5, 4.4), sharex=True)
	equity = _run().daily_equity
	top.plot(equity.index, equity, color=BLUE, label="Equity")
	top.plot(equity.index, equity.cummax(), color=ORANGE, linestyle="--", label="Highest so far")
	top.set_title("Equity and its peak")
	top.legend(loc="lower right")
	declines = metrics.drawdown(equity)
	bottom.fill_between(declines.index, declines, color=RED, alpha=0.5, linewidth=0)
	bottom.set_title("Drawdown: the distance between the two")
	_in_percent(bottom)


def max_drawdown() -> None:
	ax = _start()
	equity = _run().daily_equity
	declines = metrics.drawdown(equity)
	low = declines.idxmin()
	peak = equity[:low].idxmax()
	ax.plot(equity.index, equity, color=BLUE)
	ax.scatter([peak, low], equity[[peak, low]], color=RED, zorder=3)
	ax.annotate("Peak", (peak, equity[peak]), (0, 8), textcoords="offset points", ha="center")
	ax.annotate(
		f"{declines.min():.0%}",
		(low, equity[low]),
		(0, -16),
		textcoords="offset points",
		ha="center",
		fontweight="bold",
	)
	ax.margins(y=0.15)
	ax.set_title("The worst fall, from a peak to the lowest point after it")


# --- RATIOS ---


def sharpe_ratio() -> None:
	ax = _start()
	for size, color in ((0.06, BLUE), (0.25, ORANGE)):
		returns = _make_returns(5, yearly_return=0.12, volatility=size)
		ratio = metrics.sharpe_ratio(returns, risk_free_rate=0.0, periods_per_year=252)
		ax.plot(DAYS, _grow(returns), color=color, label=f"Sharpe ratio {ratio:.1f}")
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.set_title("The same average return, with little and with much risk")
	ax.legend(loc="upper left")
	_in_percent(ax)


def sortino_ratio() -> None:
	ax = _start()
	returns = _make_returns(3, yearly_return=0.1, volatility=0.2)
	ax.bar(DAYS, returns.clip(lower=0), color=MUTED, alpha=0.4, width=1.6, label="Ignored")
	ax.bar(DAYS, returns.clip(upper=0), color=RED, width=1.6, label="Counts as risk")
	ax.set_title("Only the bad days count as risk")
	ax.legend(ncols=2, loc="upper left")
	ax.margins(y=0.3)
	_in_percent(ax)


def calmar_ratio() -> None:
	ax = _start(height=2.4)
	equity = _run().daily_equity
	growth = metrics.cagr(equity, periods_per_year=252)
	worst = abs(metrics.max_drawdown(equity))
	bars = ax.barh(
		["Worst drawdown", "Growth per year"], [worst, growth], color=[RED, GREEN], height=0.5
	)
	ax.bar_label(bars, fmt="{:.1%}", padding=4)
	ax.grid(visible=False)
	ax.margins(x=0.15)
	ax.set_title(f"{growth:.1%} / {worst:.1%} = {metrics.calmar_ratio(growth, worst):.2f}")
	_in_percent(ax, "x")


# --- SIGNIFICANCE ---


def sharpe_tstat() -> None:
	ax = _start()
	years = np.linspace(0, 10, 200)
	for ratio, color in ((0.5, ORANGE), (1.0, BLUE), (2.0, GREEN)):
		ax.plot(years, ratio * np.sqrt(years), color=color)
		ax.annotate(f" Sharpe {ratio:g}", (10, ratio * 10**0.5), va="center")
	ax.axhline(2, color=MUTED, linestyle="--", linewidth=1)
	ax.annotate("Rarely luck above this line", (9.9, 2.12), ha="right", color=MUTED)
	ax.set_xlim(0, 11.8)
	ax.set_xlabel("Years of data")
	ax.set_ylabel("t-statistic")
	ax.set_title("The lower the Sharpe ratio, the more years you need")


def sharpe_pvalue() -> None:
	ax = _start()
	x = np.linspace(-4, 4, 400)
	density = t_distribution.pdf(x, df=999)
	ax.plot(x, density, color=MUTED)
	tail = x >= 1.19
	ax.fill_between(x[tail], density[tail], color=RED, alpha=0.5, linewidth=0)
	ax.axvline(1.19, color=BLUE)
	ax.annotate(" Your t-statistic", (1.19, 0.36), color=MUTED)
	ax.annotate(f"p-value: {t_distribution.sf(1.19, df=999):.0%} of the area", (1.5, 0.15))
	ax.set_yticks([])
	ax.set_xlabel("t-statistic of a strategy without any skill")
	ax.set_title("How often luck alone does at least as well")


# --- AGAINST A BENCHMARK ---


def _make_pair() -> tuple[pd.Series, pd.Series]:
	"""Returns of a strategy that follows a benchmark in part, and of the benchmark."""
	benchmark = _make_returns(8, yearly_return=0.08, volatility=0.16)
	own = _make_returns(9, yearly_return=0.06, volatility=0.06)
	return 0.6 * benchmark + own, benchmark


def active_returns() -> None:
	ax = _start()
	active = metrics.active_returns(*_make_pair()).iloc[:60]
	ax.bar(active.index, active, color=np.where(active > 0, GREEN, RED), width=1)
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.set_title("Days when the strategy was better (up) or worse (down)")
	_in_percent(ax)


def beta() -> None:
	ax = _start(width=5.5, height=4)
	returns, benchmark = _make_pair()
	slope = metrics.beta(returns, benchmark)
	ax.scatter(benchmark, returns, color=BLUE, alpha=0.4, s=14, linewidth=0)
	x = np.array([benchmark.min(), benchmark.max()])
	ax.plot(
		x,
		returns.mean() + slope * (x - benchmark.mean()),
		color=ORANGE,
		label=f"Slope: {slope:.2f}",
	)
	ax.set_xlabel("Benchmark, each day")
	ax.set_ylabel("Strategy, each day")
	ax.set_title("Beta is the slope of the line")
	ax.legend(loc="upper left")
	_in_percent(ax)
	_in_percent(ax, "x")


def alpha() -> None:
	ax = _start(height=2.8)
	returns, benchmark = _make_pair()
	added = metrics.alpha(returns, benchmark, risk_free_rate=0.0, periods_per_year=252)
	explained = returns.mean() * 252 - added
	ax.barh([""], [explained], color=ORANGE, height=0.4, label="What beta explains")
	ax.barh([""], [added], left=[explained + 0.0005], color=BLUE, height=0.4, label="Alpha")
	ax.annotate(f"{explained:.1%}", (explained / 2, 0), ha="center", va="center", color="white")
	ax.annotate(f"{added:.1%}", (explained + added / 2, 0), ha="center", va="center", color="white")
	ax.grid(visible=False)
	ax.set_ylim(-0.35, 0.6)
	ax.set_title("Where the yearly return came from")
	ax.legend(ncols=2, loc="upper left")
	_in_percent(ax, "x")


def tracking_error() -> None:
	ax = _start()
	benchmark = _make_returns(8, yearly_return=0.08, volatility=0.16)
	ax.plot(DAYS, _grow(benchmark), color=MUTED, linewidth=2.4, label="Benchmark")
	for size, color in ((0.02, BLUE), (0.12, ORANGE)):
		returns = benchmark + _make_returns(9, yearly_return=0.0, volatility=size)
		error = metrics.tracking_error(returns, benchmark, periods_per_year=252)
		ax.plot(DAYS, _grow(returns), color=color, label=f"Tracking error {error:.0%}")
	ax.set_title("Close to the benchmark, and far from it")
	ax.legend(loc="upper left")
	_in_percent(ax)


def information_ratio() -> None:
	ax = _start()
	for size, color in ((0.03, BLUE), (0.15, ORANGE)):
		active = _make_returns(9, yearly_return=0.05, volatility=size)
		ratio = metrics.sharpe_ratio(active, risk_free_rate=0.0, periods_per_year=252)
		ax.plot(DAYS, active.cumsum(), color=color, label=f"Information ratio {ratio:.1f}")
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.set_title("The same lead over the benchmark, won steadily and by chance")
	ax.legend(loc="upper left")
	_in_percent(ax)


def correlation() -> None:
	_, axes = plt.subplots(1, 3, figsize=(7.5, 2.9), sharex=True, sharey=True)
	generator = np.random.default_rng(2)
	x = generator.normal(size=200)
	for ax, target in zip(axes, (-0.9, 0.0, 0.9), strict=True):
		y = target * x + (1 - target**2) ** 0.5 * generator.normal(size=200)
		ax.scatter(x, y, color=BLUE, alpha=0.5, s=12, linewidth=0)
		ax.set_title(f"About {target:g}")
		ax.set_xticks([])
		ax.set_yticks([])
		ax.set_xlabel("Benchmark")
	axes[0].set_ylabel("Strategy")


# --- ROLLING ---


def _draw_rolling(values: pd.Series, title: str) -> Axes:
	ax = _start()
	ax.plot(values.index, values, color=BLUE)
	ax.set_title(title)
	return ax


def rolling_sharpe_ratio() -> None:
	ax = _draw_rolling(_run().rolling(126).sharpe_ratio, "Sharpe ratio of the last 126 days")
	ax.axhline(0, color=MUTED, linewidth=0.8)


def rolling_volatility() -> None:
	_in_percent(_draw_rolling(_run().rolling(63).volatility, "Volatility of the last 63 days"))


def rolling_max_drawdown() -> None:
	_in_percent(_draw_rolling(_run().rolling(63).max_drawdown, "Worst fall in the last 63 days"))


def rolling_beta() -> None:
	_draw_rolling(
		_run().rolling(63).beta, "Beta of the last 63 days, compared with holding the stock"
	)


# --- TRADES ---


def _draw_trades(title: str) -> Axes:
	ax = _start(height=2.8)
	colors = [GREEN if pnl > 0 else RED for pnl in PNLS]
	bars = ax.bar(range(1, len(PNLS) + 1), PNLS, color=colors, width=0.6)
	ax.bar_label(bars, fmt="{:+.0f}", padding=3)
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.set_xlabel("Closed trade")
	ax.margins(y=0.2)
	ax.set_title(title)
	return ax


def win_rate() -> None:
	_draw_trades(f"5 of 8 trades made money: a win rate of {metrics.win_rate(PNLS):.1%}")


def profit_factor() -> None:
	won = sum(pnl for pnl in PNLS if pnl > 0)
	lost = -sum(pnl for pnl in PNLS if pnl < 0)
	ax = _start(height=2.4)
	bars = ax.barh(["Lost", "Won"], [lost, won], color=[RED, GREEN], height=0.5)
	ax.bar_label(bars, padding=4)
	ax.grid(visible=False)
	ax.set_title(f"{won:.0f} / {lost:.0f} = {metrics.profit_factor(PNLS):.1f}")


def expectancy() -> None:
	average = metrics.expectancy(PNLS)
	ax = _draw_trades(f"The average of all closed trades is {average:+.0f}")
	ax.axhline(average, color=BLUE, linestyle="--")
