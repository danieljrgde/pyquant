"""The interactive charts of the documentation. Each has the name of what it shows."""

from functools import cache

import altair as alt
from price_stream import make_stream
from sample_data import make_prices
from sma_crossover import SmaCrossover

from pyquant import Backtest, BacktestResults, Broker
from pyquant.performance.plots import interactive

type Chart = alt.Chart | alt.LayerChart | alt.VConcatChart


@cache
def _run() -> BacktestResults:
	return Backtest(SmaCrossover(), Broker(cash=10_000)).run(
		make_stream(AAPL=make_prices()), benchmark=make_prices(seed=7)["close"]
	)


# --- THE PLOTS OF RESULTS ---


def equity() -> Chart:
	return interactive.build_equity_chart(_run().equity_curve)


def cumulative_returns() -> Chart:
	return interactive.build_cumulative_returns_chart(_run().equity_curve, _run().benchmark)


def drawdown() -> Chart:
	return interactive.build_drawdown_chart(_run().equity_curve)


def returns() -> Chart:
	return interactive.build_returns_chart(_run().equity_curve)


def trades() -> Chart:
	chart = interactive.build_trades_chart(_run().closed_trades)
	if chart is None:
		raise ValueError("The strategy closed no trades, so there is nothing to show.")
	return chart


def dashboard() -> Chart:
	return interactive.build_dashboard(_run())


# --- THE FUNCTIONS THAT BUILD THEM ---

build_equity_chart = equity
build_cumulative_returns_chart = cumulative_returns
build_drawdown_chart = drawdown
build_returns_chart = returns
build_trades_chart = trades
build_dashboard = dashboard


def build_candle_chart() -> Chart:
	prices = make_prices(days=120)
	average = prices["close"].rolling(20).mean()
	return interactive.build_candle_chart(prices, "AAPL", overlays={"20-day average": average})
