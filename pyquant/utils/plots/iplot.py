import pandas as pd

# -------------------------------- #
# --- CONSTANTS ------------------ #
# -------------------------------- #

_BLUE = "#4C78A8"
_ORANGE = "#F58518"
_GREEN = "#26A69A"
_RED = "#EF5350"

# -------------------------------- #
# --- CANDLES -------------------- #
# -------------------------------- #


def iplot_candles(
	data: pd.DataFrame,
	symbol: str = "",
	overlays: dict[str, pd.Series] | None = None,
):
	"""Interactive candlestick chart with volume-brush zoom.

	data must have a DatetimeIndex and columns open, high, low, close, volume.
	Drag on the volume panel to zoom the price panel to that date range.
	overlays: named price series to overlay as lines (e.g. moving averages).
	"""
	import altair as alt

	# Obtain dataframe
	df = data.copy()
	df.columns = [c.lower() for c in df.columns]
	df.index.name = "date"
	df = df.reset_index()
	df["date"] = pd.to_datetime(df["date"])
	if overlays:
		for name, series in overlays.items():
			aligned = series.reindex(pd.to_datetime(df["date"].values))
			df[name] = aligned.values

	# Define interactions
	brush = alt.selection_interval(encodings=["x"])
	ov_sel = (
		alt.selection_point(fields=["indicator"], bind="legend") if overlays else None
	)

	# Define base chart
	candle_color = alt.condition(
		"datum.close >= datum.open",
		alt.value(_GREEN),
		alt.value(_RED),
	)
	tooltip = [
		alt.Tooltip("date:T", title="Date"),
		alt.Tooltip("open:Q", title="Open", format=".2f"),
		alt.Tooltip("high:Q", title="High", format=".2f"),
		alt.Tooltip("low:Q", title="Low", format=".2f"),
		alt.Tooltip("close:Q", title="Close", format=".2f"),
		alt.Tooltip("volume:Q", title="Volume", format="~s"),
	]
	if overlays:
		tooltip += [alt.Tooltip(f"{n}:Q", title=n, format=".2f") for n in overlays]
	x_zoomed = (
		alt.X("date:T", title=None)
		.scale(domain=brush)
		.axis(format="%b %Y", labelAngle=-45)
	)

	# Create chart elements
	bars = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=x_zoomed,
			y=alt.Y("open:Q", title="Price"),
			y2=alt.Y2("close:Q"),
			color=candle_color,
			tooltip=tooltip,
		)
	)
	wicks = (
		alt.Chart(df)
		.mark_rule(size=1)
		.encode(
			x=x_zoomed,
			y=alt.Y("low:Q").scale(zero=False),
			y2=alt.Y2("high:Q"),
			color=candle_color,
		)
	)
	layers = [bars, wicks]
	if overlays:
		for name in overlays:
			layer = (
				alt.Chart(df)
				.mark_line(size=1.5)
				.encode(
					x=alt.X("date:T").scale(domain=brush),
					y=alt.Y(f"{name}:Q").scale(zero=False),
					color=alt.Color("indicator:N", legend=alt.Legend(title="Overlays")),
					opacity=alt.condition(ov_sel, alt.value(1), alt.value(0.15)),
				)
				.transform_calculate(indicator=f'"{name}"')
				.add_params(ov_sel)
			)
			layers.append(layer)

	price_panel = alt.layer(*layers).properties(
		title=alt.Title(symbol or "Candlestick", fontSize=18),
		width=900,
		height=350,
	)
	volume_panel = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=alt.X("date:T", title="Date"),
			y=alt.Y("volume:Q", title="Volume").axis(format="~s"),
			color=candle_color,
		)
		.add_params(brush)
		.properties(width=900, height=80)
	)

	# Configure and return
	return (
		alt.vconcat(price_panel, volume_panel)
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- EQUITY --------------------- #
# -------------------------------- #


def iplot_equity(equity_curve: pd.Series):
	"""Interactive equity curve. Scroll/drag to zoom and pan."""
	import altair as alt

	# Obtain dataframe
	df = equity_curve.rename("equity").reset_index()
	df.columns = ["date", "equity"]

	# Define base chart
	chart = (
		alt.Chart(df)
		.mark_line(color=_BLUE)
		.encode(
			x=alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45),
			y=alt.Y("equity:Q", title="Portfolio Value"),
			tooltip=[
				alt.Tooltip("date:T", title="Date"),
				alt.Tooltip("equity:Q", title="Value", format=",.2f"),
			],
		)
		.properties(title=alt.Title("Equity Curve", fontSize=18), width=900, height=350)
		.interactive()
	)

	# Configure and return
	return (
		chart
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- CUMULATIVE RETURNS --------- #
# -------------------------------- #


def iplot_cumulative_returns(
	equity_curve: pd.Series,
	benchmark: pd.Series | None = None,
):
	"""Cumulative return chart normalized to start at 0%."""
	import altair as alt

	# Obtain dataframe
	cum = (equity_curve / equity_curve.iloc[0] - 1).rename("return")
	df = cum.reset_index()
	df.columns = ["date", "return"]
	df["series"] = "Strategy"
	if benchmark is not None:
		bm_aligned = benchmark.reindex(equity_curve.index, method="ffill").dropna()
		cum_bm = (bm_aligned / bm_aligned.iloc[0] - 1).rename("return")
		bm_df = cum_bm.reset_index()
		bm_df.columns = ["date", "return"]
		bm_df["series"] = "Benchmark"
		df = pd.concat([df, bm_df], ignore_index=True)

	# Define base chart
	color_scale = alt.Scale(domain=["Strategy", "Benchmark"], range=[_BLUE, _ORANGE])
	dash_scale = alt.Scale(domain=["Strategy", "Benchmark"], range=[[0], [6, 3]])
	chart = (
		alt.Chart(df)
		.mark_line()
		.encode(
			x=alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45),
			y=alt.Y("return:Q", title="Cumulative Return").axis(format=".0%"),
			color=alt.Color("series:N", scale=color_scale, legend=alt.Legend(title="")),
			strokeDash=alt.StrokeDash("series:N", scale=dash_scale, legend=None),
			tooltip=[
				alt.Tooltip("date:T", title="Date"),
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

	# Configure and return
	return (
		chart
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- DRAWDOWN ------------------- #
# -------------------------------- #


def iplot_drawdown(equity_curve: pd.Series):
	"""Drawdown chart with max and average drawdown reference lines.

	Click a legend entry to highlight that series and dim the others.
	"""
	import altair as alt

	# Obtain dataframe
	dd = (equity_curve - equity_curve.cummax()) / equity_curve.cummax()
	df = dd.rename("drawdown").reset_index()
	df.columns = ["date", "drawdown"]
	df["max_drawdown"] = dd.min()
	df["avg_drawdown"] = dd.mean()

	# Define interactions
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

	# Define base chart
	base = alt.Chart(df).encode(
		x=alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45),
		tooltip=[
			alt.Tooltip("date:T", title="Date"),
			alt.Tooltip("drawdown:Q", title="Drawdown", format=".2%"),
			alt.Tooltip("max_drawdown:Q", title="Max Drawdown", format=".2%"),
			alt.Tooltip("avg_drawdown:Q", title="Avg Drawdown", format=".2%"),
		],
	)

	# Create chart elements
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

	# Configure and return
	return (
		(area + max_line + avg_line)
		.add_params(selection)
		.properties(title=alt.Title("Drawdown", fontSize=18), width=900, height=350)
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- RETURNS -------------------- #
# -------------------------------- #


def iplot_returns(equity_curve: pd.Series):
	"""Return distribution histogram with positive/negative coloring and mean line."""
	import altair as alt

	# Obtain dataframe
	rets = equity_curve.pct_change().dropna()
	df = pd.DataFrame({"return": rets.to_numpy()})
	df_mean = pd.DataFrame({"mean": [rets.mean()]})

	# Create chart elements
	histogram = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=alt.X("return:Q", bin=alt.Bin(maxbins=60), title="Daily Return").axis(
				format=".1%"
			),
			y=alt.Y("count():Q", title="Frequency"),
			color=alt.condition(
				"datum.return >= 0",
				alt.value(_GREEN),
				alt.value(_RED),
			),
			tooltip=[alt.Tooltip("count():Q", title="Count")],
		)
	)
	mean_rule = (
		alt.Chart(df_mean)
		.mark_rule(color="black", size=1.5, strokeDash=[5, 3])
		.encode(x=alt.X("mean:Q").axis(format=".2%"))
	)

	# Configure and return
	return (
		(histogram + mean_rule)
		.properties(
			title=alt.Title("Return Distribution", fontSize=18),
			width=600,
			height=350,
		)
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- TRADES --------------------- #
# -------------------------------- #


def iplot_trades(closed_pnls: list[tuple[str, float]]):
	"""Trade P&L distribution histogram with positive/negative coloring."""
	import altair as alt

	if not closed_pnls:
		return None

	# Obtain dataframe
	df = pd.DataFrame({"pnl": [p for _, p in closed_pnls]})
	df_zero = pd.DataFrame({"x": [0.0]})

	# Create chart elements
	histogram = (
		alt.Chart(df)
		.mark_bar()
		.encode(
			x=alt.X("pnl:Q", bin=alt.Bin(maxbins=50), title="P&L"),
			y=alt.Y("count():Q", title="Frequency"),
			color=alt.condition(
				"datum.pnl >= 0",
				alt.value(_GREEN),
				alt.value(_RED),
			),
			tooltip=[alt.Tooltip("count():Q", title="Count")],
		)
	)
	zero_rule = (
		alt.Chart(df_zero)
		.mark_rule(color="black", size=1.5, strokeDash=[5, 3])
		.encode(x=alt.X("x:Q"))
	)

	# Configure and return
	return (
		(histogram + zero_rule)
		.properties(
			title=alt.Title("Trade P&L Distribution", fontSize=18),
			width=600,
			height=350,
		)
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)


# -------------------------------- #
# --- DASHBOARD ------------------ #
# -------------------------------- #


def iplot_dashboard(results):
	"""Four-panel dashboard: equity, drawdown, return distribution, trade P&L."""
	import altair as alt

	# Obtain dataframes
	eq = results.equity_curve
	dd = (eq - eq.cummax()) / eq.cummax()

	eq_df = eq.rename("equity").reset_index()
	eq_df.columns = ["date", "equity"]

	dd_df = dd.rename("drawdown").reset_index()
	dd_df.columns = ["date", "drawdown"]

	rets = eq.pct_change().dropna()
	df_rets = pd.DataFrame({"return": rets.to_numpy()})

	# Create chart elements
	equity = (
		alt.Chart(eq_df)
		.mark_line(color=_BLUE)
		.encode(
			x=alt.X("date:T", title=None).axis(format="%b %Y", labelAngle=-45),
			y=alt.Y("equity:Q", title="Portfolio Value"),
			tooltip=[
				alt.Tooltip("date:T", title="Date"),
				alt.Tooltip("equity:Q", title="Value", format=",.2f"),
			],
		)
		.properties(title="Equity Curve", width=900, height=280)
		.interactive()
	)

	drawdown = (
		alt.Chart(dd_df)
		.mark_area(color=_RED, opacity=0.5, line={"color": _RED})
		.encode(
			x=alt.X("date:T", title=None).axis(format="%b %Y", labelAngle=-45),
			y=alt.Y("drawdown:Q", title="Drawdown").axis(format=".0%"),
			tooltip=[
				alt.Tooltip("date:T", title="Date"),
				alt.Tooltip("drawdown:Q", title="Drawdown", format=".2%"),
			],
		)
		.properties(title="Drawdown", width=900, height=180)
	)

	returns = (
		alt.Chart(df_rets)
		.mark_bar()
		.encode(
			x=alt.X("return:Q", bin=alt.Bin(maxbins=50), title="Daily Return").axis(
				format=".1%"
			),
			y=alt.Y("count():Q", title="Frequency"),
			color=alt.condition(
				"datum.return >= 0",
				alt.value(_GREEN),
				alt.value(_RED),
			),
		)
		.properties(title="Return Distribution", width=430, height=240)
	)

	if results.closed_pnls:
		df_pnl = pd.DataFrame({"pnl": [p for _, p in results.closed_pnls]})
		trades = (
			alt.Chart(df_pnl)
			.mark_bar()
			.encode(
				x=alt.X("pnl:Q", bin=alt.Bin(maxbins=50), title="P&L"),
				y=alt.Y("count():Q", title="Frequency"),
				color=alt.condition(
					"datum.pnl >= 0",
					alt.value(_GREEN),
					alt.value(_RED),
				),
			)
			.properties(title="Trade P&L", width=430, height=240)
		)
		bottom = returns | trades
	else:
		bottom = returns

	# Configure and return
	return (
		alt.vconcat(equity, drawdown, bottom)
		.configure_axis(labelFontSize=13, titleFontSize=15)
		.configure_view(strokeWidth=0)
	)
