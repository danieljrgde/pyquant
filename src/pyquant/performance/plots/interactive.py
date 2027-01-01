import json
import sys
from typing import Any

import altair as alt
import numpy as np
import pandas as pd

from pyquant.performance.metrics import drawdown
from pyquant.performance.results import BacktestResults
from pyquant.portfolio import ClosedTrade

_BLUE = "#4C78A8"
_ORANGE = "#F58518"
_GREEN = "#26A69A"
_RED = "#EF5350"

# Two-line labels, clear at any zoom: time over day, or day over year
_DATE_LABEL = (
	"hours(datum.value) || minutes(datum.value)"
	" ? [timeFormat(datum.value, '%H:%M'), timeFormat(datum.value, '%b %d')]"
	" : [timeFormat(datum.value, '%b %d'), timeFormat(datum.value, '%Y')]"
)

_MAX_ROWS = 200_000


def build_candle_chart(
	data: pd.DataFrame,
	symbol: str = "",
	overlays: dict[str, pd.Series] | None = None,
) -> alt.VConcatChart:
	"""Draw prices as candles, with the volume below.

	Each candle is a bar: the body goes from open to close, green if the price rose, and the
	thin line from low to high. Drag over the volume to zoom into those dates. Click a name
	in the legend to highlight its line.

	Args:
		data: A table indexed by date, with the columns open, high, low, close and volume.
		symbol: The title.
		overlays: Lines to draw over the prices, such as moving averages, by name.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

	Example:
		>>> from pyquant.performance.plots.interactive import build_candle_chart
		>>> from sample_data import make_prices  # made-up prices, from the examples folder
		>>> prices = make_prices(days=120)
		>>> average = prices["close"].rolling(20).mean()
		>>> chart = build_candle_chart(prices, "AAPL", overlays={"20-day average": average})
	"""
	overlays = overlays or {}
	df = _candle_frame(data, list(overlays.values()))
	brush = alt.selection_interval(encodings=["x"])
	x_zoomed = _date_axis(title=None).scale(domain=brush)

	layers = _candles(df, x_zoomed, overlay_names=list(overlays))
	if overlays:
		layers += _overlay_lines(df, x_zoomed, names=list(overlays))
	price_panel = (
		alt.layer(*layers)
		.transform_filter(brush)  # so the price axis fits the zoomed bars
		.properties(
			title=alt.Title(symbol or "Candlestick", fontSize=18),
			width=900,
			height=350,
		)
	)
	volume_panel = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=_date_axis(),
			y=alt.Y("volume:Q", title="Volume").axis(format="~s"),
			color=_green_if("datum.close >= datum.open"),
		)
		.add_params(brush)
		.properties(width=900, height=80)
	)
	return _style(alt.vconcat(price_panel, volume_panel))


def _candle_frame(data: pd.DataFrame, overlays: list[pd.Series]) -> pd.DataFrame:
	"""Lowercase columns, a date column, and one overlay_<i> column per overlay."""
	df = data.copy()
	df.columns = [c.lower() for c in df.columns]
	df.index.name = "date"
	df = df.reset_index()
	df["date"] = pd.to_datetime(df["date"])
	# Plain column names: Altair would parse a name like "mean(x)" or "a:b"
	for i, series in enumerate(overlays):
		df[f"overlay_{i}"] = series.reindex(data.index).to_numpy()
	return df


def _candles(df: pd.DataFrame, x: alt.X, overlay_names: list[str]) -> list[alt.Chart]:
	"""Candle bodies and wicks. The tooltip also lists the overlay values."""
	color = _green_if("datum.close >= datum.open")
	tooltip = [
		_date_tooltip(df),
		alt.Tooltip("open:Q", title="Open", format=".2f"),
		alt.Tooltip("high:Q", title="High", format=".2f"),
		alt.Tooltip("low:Q", title="Low", format=".2f"),
		alt.Tooltip("close:Q", title="Close", format=".2f"),
		alt.Tooltip("volume:Q", title="Volume", format="~s"),
		*(
			alt.Tooltip(f"overlay_{i}:Q", title=name, format=".2f")
			for i, name in enumerate(overlay_names)
		),
	]
	bodies = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=x,
			y=alt.Y("open:Q", title="Price"),
			y2=alt.Y2("close:Q"),
			color=color,
			tooltip=tooltip,
		)
	)
	wicks = (
		alt.Chart(df)
		.mark_rule(size=1)
		.encode(
			x=x,
			y=alt.Y("low:Q").scale(zero=False),
			y2=alt.Y2("high:Q"),
			color=color,
		)
	)
	return [bodies, wicks]


def _overlay_lines(df: pd.DataFrame, x: alt.X, names: list[str]) -> list[alt.Chart]:
	"""One line per overlay. Click a legend entry to dim the others."""
	selection = alt.selection_point(fields=["indicator"], bind="legend")
	return [
		alt.Chart(df)
		.mark_line(size=1.5)
		.encode(
			x=x,
			y=alt.Y(f"overlay_{i}:Q").scale(zero=False),
			color=alt.Color("indicator:N", legend=alt.Legend(title="Overlays")),
			opacity=alt.condition(selection, alt.value(1), alt.value(0.15)),
		)
		.transform_calculate(indicator=json.dumps(name))
		.add_params(selection)
		for i, name in enumerate(names)
	]


def build_equity_chart(equity_curve: pd.Series) -> alt.Chart:
	"""Draw what the account was worth over time. Scroll to zoom, and drag to move.

	Args:
		equity_curve: The equity, indexed by date.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_equity_chart(results.equity_curve)
	"""
	chart = (
		_equity_line(equity_curve, x_title="Date")
		.properties(title=alt.Title("Equity Curve", fontSize=18), width=900, height=350)
		.interactive()
	)
	return _style(chart)


def build_cumulative_returns_chart(
	equity_curve: pd.Series,
	benchmark: pd.Series | None = None,
) -> alt.Chart:
	"""Draw the growth since the start, next to that of a benchmark.

	Args:
		equity_curve: The equity, indexed by date.
		benchmark: Prices to compare with, indexed by date.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_cumulative_returns_chart(results.equity_curve)
	"""
	df = _series_frame(equity_curve / equity_curve.iloc[0] - 1, "return")
	df["series"] = "Strategy"
	if benchmark is not None:
		bm_aligned = benchmark.reindex(equity_curve.index, method="ffill").dropna()
		bm_df = _series_frame(bm_aligned / bm_aligned.iloc[0] - 1, "return")
		bm_df["series"] = "Benchmark"
		df = pd.concat([df, bm_df], ignore_index=True)

	names = ["Strategy"] if benchmark is None else ["Strategy", "Benchmark"]
	color_scale = alt.Scale(domain=names, range=[_BLUE, _ORANGE][: len(names)])
	dash_scale = alt.Scale(domain=names, range=[[0], [6, 3]][: len(names)])
	chart = (
		alt.Chart(df)
		.mark_line()
		.encode(
			x=_date_axis(),
			y=alt.Y("return:Q", title="Cumulative Return").axis(format=".0%"),
			color=alt.Color("series:N", scale=color_scale, legend=alt.Legend(title="")),
			strokeDash=alt.StrokeDash("series:N", scale=dash_scale, legend=None),
			tooltip=[
				_date_tooltip(df),
				alt.Tooltip("return:Q", title="Return", format=".2%"),
				alt.Tooltip("series:N", title="Series"),
			],
		)
		.properties(
			title=alt.Title("Cumulative Return", fontSize=18),
			width=900,
			height=350,
		)
		.interactive()
	)

	return _style(chart)


def build_drawdown_chart(equity_curve: pd.Series) -> alt.LayerChart:
	"""Draw how far the equity was below its last peak, with the worst and the average.

	Click a name in the legend to highlight it.

	Args:
		equity_curve: The equity, indexed by date.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_drawdown_chart(results.equity_curve)
	"""
	declines = drawdown(equity_curve)
	df = _series_frame(declines, "drawdown")
	df["max_drawdown"] = declines.min()
	df["avg_drawdown"] = declines.mean()

	selection = alt.selection_point(fields=["category"], bind="legend")
	color_scale = alt.condition(
		selection,
		alt.Color(
			"category:N",
			scale=alt.Scale(
				domain=["Drawdown", "Max Drawdown", "Avg Drawdown"],
				range=[_BLUE, _RED, _ORANGE],
			),
			legend=alt.Legend(title=""),
		),
		alt.value("lightgray"),
	)

	base = alt.Chart(df).encode(
		x=_date_axis(),
		tooltip=[
			_date_tooltip(df),
			alt.Tooltip("drawdown:Q", title="Drawdown", format=".2%"),
			alt.Tooltip("max_drawdown:Q", title="Max Drawdown", format=".2%"),
			alt.Tooltip("avg_drawdown:Q", title="Avg Drawdown", format=".2%"),
		],
	)

	area = (
		base.mark_area(opacity=0.5, line=True)
		.encode(
			y=alt.Y("drawdown:Q", title="Drawdown").axis(format=".0%"),
			color=color_scale,
		)
		.transform_calculate(category="'Drawdown'")
	)
	max_line = (
		base.mark_line(strokeDash=[6, 3])
		.encode(
			y=alt.Y("max_drawdown:Q").axis(format=".0%"),
			color=color_scale,
		)
		.transform_calculate(category="'Max Drawdown'")
	)
	avg_line = (
		base.mark_line(strokeDash=[3, 3])
		.encode(
			y=alt.Y("avg_drawdown:Q").axis(format=".0%"),
			color=color_scale,
		)
		.transform_calculate(category="'Avg Drawdown'")
	)

	return _style(
		alt.LayerChart(layer=[area, max_line, avg_line])
		.add_params(selection)
		.properties(title=alt.Title("Drawdown", fontSize=18), width=900, height=350)
	)


def build_returns_chart(equity_curve: pd.Series) -> alt.LayerChart:
	"""Draw how often returns of each size came up. The dashed line is the average.

	Args:
		equity_curve: The equity, indexed by date.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_returns_chart(results.equity_curve)
	"""
	returns = equity_curve.pct_change().dropna()
	histogram = _histogram(
		returns.to_numpy(),
		"return",
		title="Return",
		x_format=".1%",
		maxbins=60,
		tooltip=True,
	)
	mean = _vertical_rule("mean", returns.mean(), x_format=".2%").encode(
		tooltip=alt.Tooltip("mean:Q", title="Mean", format=".3%")
	)
	return _style(
		alt.LayerChart(layer=[histogram, mean]).properties(
			title=alt.Title("Return Distribution", fontSize=18), width=600, height=350
		)
	)


def build_trades_chart(closed_trades: list[ClosedTrade]) -> alt.LayerChart | None:
	"""Draw how often closed trades won or lost how much.

	Args:
		closed_trades: The trades, such as `results.closed_trades`.

	Returns:
		The chart, or None without any trades.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_trades_chart(results.closed_trades)
	"""
	if not closed_trades:
		return None
	pnls = [trade.pnl for trade in closed_trades]
	histogram = _histogram(pnls, "pnl", title="P&L", tooltip=True)
	return _style(
		alt.LayerChart(layer=[histogram, _vertical_rule("x", 0.0)]).properties(
			title=alt.Title("Trade P&L Distribution", fontSize=18),
			width=600,
			height=350,
		)
	)


def build_dashboard(results: BacktestResults) -> alt.VConcatChart:
	"""Draw equity, drawdown, returns and trades in one chart.

	Args:
		results: What to show.

	Returns:
		The chart. Show it, change it, or save it with `chart.save("chart.html")`.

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
		>>> from pyquant.performance.plots import interactive
		>>> chart = interactive.build_dashboard(results)
	"""
	equity = (
		_equity_line(results.equity_curve, x_title=None)
		.properties(title="Equity Curve", width=900, height=280)
		.interactive()
	)

	df = _series_frame(drawdown(results.equity_curve), "drawdown")
	drawdown_panel = (
		alt.Chart(df)
		.mark_area(color=_RED, opacity=0.5, line={"color": _RED})
		.encode(
			x=_date_axis(title=None),
			y=alt.Y("drawdown:Q", title="Drawdown").axis(format=".0%"),
			tooltip=[
				_date_tooltip(df),
				alt.Tooltip("drawdown:Q", title="Drawdown", format=".2%"),
			],
		)
		.properties(title="Drawdown", width=900, height=180)
	)

	returns = results.equity_curve.pct_change().dropna().to_numpy()
	bottom = _histogram(returns, "return", title="Return", x_format=".1%").properties(
		title="Return Distribution", width=430, height=240
	)
	if results.closed_trades:
		pnls = [trade.pnl for trade in results.closed_trades]
		bottom |= _histogram(pnls, "pnl", title="P&L").properties(
			title="Trade P&L", width=430, height=240
		)

	return _style(alt.vconcat(equity, drawdown_panel, bottom))


class InteractivePlots:
	"""Plots you can zoom, move and hover over. They need the `plots` extra.

	You get them from `BacktestResults.interactive_plots`. They show up in the notebook, or
	in your web browser when run from a script.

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
		>>> results.interactive_plots.dashboard()  # doctest: +SKIP
	"""

	def __init__(self, results: BacktestResults) -> None:
		self._results = results

	def equity(self) -> None:
		"""What the account was worth over time. Scroll to zoom, and drag to move."""
		_show(build_equity_chart(self._results.equity_curve))

	def cumulative_returns(self) -> None:
		"""The growth since the start, next to that of the benchmark if you gave one."""
		_show(
			build_cumulative_returns_chart(
				self._results.equity_curve, benchmark=self._results.benchmark
			)
		)

	def drawdown(self) -> None:
		"""How far the equity was below its last peak, with the worst and the average."""
		_show(build_drawdown_chart(self._results.equity_curve))

	def returns(self) -> None:
		"""How often returns of each size came up. The dashed line is the average."""
		_show(build_returns_chart(self._results.equity_curve))

	def trades(self) -> None:
		"""How often closed trades won or lost how much. Shows nothing without trades."""
		chart = build_trades_chart(self._results.closed_trades)
		if chart is not None:
			_show(chart)

	def dashboard(self) -> None:
		"""Equity, drawdown, returns and trades in one chart."""
		_show(build_dashboard(self._results))


def _show(chart: alt.Chart | alt.LayerChart | alt.VConcatChart) -> None:
	"""Show a chart in the notebook, or else in the web browser.

	Altair's default needs a notebook. A renderer that the user chose is left alone.
	"""
	renderers = alt.renderers
	if renderers.active != "default" or _is_notebook():
		chart.show()
		return
	options = renderers.options
	renderers.enable("browser")
	try:
		chart.show()
	finally:
		renderers.enable("default", **options)


def _is_notebook() -> bool:
	ipython = sys.modules.get("IPython")  # always loaded inside a notebook
	return ipython is not None and hasattr(ipython.get_ipython(), "kernel")


def _series_frame(series: pd.Series, name: str) -> pd.DataFrame:
	"""Turn a date-indexed series into a frame with columns date and `name`."""
	df = series.rename(name).reset_index()
	df.columns = ["date", name]
	return df


def _date_axis(title: str | None = "Date") -> alt.X:
	return alt.X("date:T", title=title).axis(labelExpr=_DATE_LABEL)


def _date_tooltip(df: pd.DataFrame) -> alt.Tooltip:
	"""Show the time of day only when the data has one."""
	daily = (df["date"] == df["date"].dt.normalize()).all()
	return alt.Tooltip("date:T", title="Date", format="%Y-%m-%d" if daily else "%Y-%m-%d %H:%M")


def _green_if(condition: str) -> Any:
	return alt.condition(condition, alt.value(_GREEN), alt.value(_RED))


def _equity_line(equity_curve: pd.Series, x_title: str | None) -> alt.Chart:
	df = _series_frame(equity_curve, "equity")
	chart: alt.Chart = (
		alt.Chart(df)
		.mark_line(color=_BLUE)
		.encode(
			x=_date_axis(x_title),
			y=alt.Y("equity:Q", title="Portfolio Value").scale(zero=False),
			tooltip=[
				_date_tooltip(df),
				alt.Tooltip("equity:Q", title="Value", format=",.2f"),
			],
		)
	)
	return chart


def _histogram(
	values: np.ndarray | list[float],
	field: str,
	*,
	title: str,
	x_format: str | None = None,
	maxbins: int = 50,
	tooltip: bool = False,
) -> alt.Chart:
	"""Histogram colored green for values at or above zero, red below."""
	x = alt.X(f"{field}:Q", bin=alt.Bin(maxbins=maxbins), title=title)
	chart: alt.Chart = (
		alt.Chart(pd.DataFrame({field: values}))
		.transform_calculate(gain=f"datum.{field} >= 0")
		.mark_bar()
		.encode(
			x=x.axis(format=x_format) if x_format else x,
			y=alt.Y("count():Q", title="Frequency").axis(
				tickMinStep=1,
				labelExpr="datum.value % 1 ? '' : format(datum.value, ',d')",
			),
			# Binning drops the raw values, so the sign has to be its own field
			color=alt.Color("gain:N", legend=None).scale(
				domain=[True, False], range=[_GREEN, _RED]
			),
			tooltip=[alt.Tooltip("count():Q", title="Count")] if tooltip else alt.Undefined,
		)
	)
	return chart


def _vertical_rule(field: str, value: float, x_format: str | None = None) -> alt.Chart:
	x = alt.X(f"{field}:Q")
	chart: alt.Chart = (
		alt.Chart(pd.DataFrame({field: [value]}))
		.mark_rule(color="black", size=1.5, strokeDash=[5, 3])
		.encode(x=x.axis(format=x_format) if x_format else x)
	)
	return chart


def _style[C: (alt.Chart, alt.LayerChart, alt.VConcatChart)](chart: C) -> C:
	"""Apply the shared look. Every chart passes through here before it's returned."""
	_allow_long_series()
	styled: C = chart.configure_axis(labelFontSize=13, titleFontSize=15).configure_view(
		strokeWidth=0
	)
	return styled


def _allow_long_series() -> None:
	"""Raise Altair's limit of 5,000 rows, which is under a month of 5-minute bars.

	Leaves a transformer or limit that the user chose alone.
	"""
	transformers = alt.data_transformers
	if transformers.active == "default" and "max_rows" not in transformers.options:
		transformers.enable("default", max_rows=_MAX_ROWS)
