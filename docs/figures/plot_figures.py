"""The static plots of the documentation, as users see them: without the look of the figures."""

from collections.abc import Callable
from functools import cache

import matplotlib.pyplot as plt
from price_stream import make_stream
from sample_data import make_prices
from sma_crossover import SmaCrossover

from pyquant import Backtest, BacktestResults, Broker


@cache
def _run() -> BacktestResults:
	return Backtest(SmaCrossover(), Broker(cash=10_000)).run(make_stream(AAPL=make_prices()))


def _draw(plot: Callable[[], None]) -> None:
	plt.rcdefaults()  # the plot directive sets the look again for the next figure
	plt.switch_backend("svg")  # which has no window to open
	plot()


def equity() -> None:
	_draw(_run().static_plots.equity)


def drawdown() -> None:
	_draw(_run().static_plots.drawdown)


def returns() -> None:
	_draw(_run().static_plots.returns)


def trades() -> None:
	_draw(_run().static_plots.trades)


def dashboard() -> None:
	_draw(_run().static_plots.dashboard)
