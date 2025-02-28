import altair as alt
import polars as pl
from pyquant.utils.technical_indicators import TechnicalIndicator
from typing import List, Dict


#------------------------------#
#--- CANDLES ------------------#
#------------------------------#

def iplot_candles(symbol: str, data: pl.DataFrame, indicators: List[TechnicalIndicator] = []):
    
    # Process data for plot
    data = data.sort("date").with_columns(
        indicator.expr(pl.col("close")).alias(indicator.name) for indicator in indicators
    )
    
    # Define interactions
    indicator_selection = alt.selection_point(fields=['indicator'], bind='legend')
    brush = alt.selection_interval(encodings=['x'])
    
    # Define base
    base = alt.Chart(data=data).encode(
        opacity=alt.condition(indicator_selection, alt.value(1), alt.value(0.1)),
        color=alt.when("datum.open <= datum.close").then(alt.value("#26A69A")).otherwise(alt.value("#EF5350")),
        tooltip=[
            alt.Tooltip("date:T", title="Date"),
            alt.Tooltip("open:Q", title="Open", format=".2f"),
            alt.Tooltip("high:Q", title="High", format=".2f"),
            alt.Tooltip("low:Q", title="Low", format=".2f"),
            alt.Tooltip("close:Q", title="Close", format=".2f"),
            alt.Tooltip("volume:Q", title="Volume", format="~s"),
            *[alt.Tooltip(indicator.name + ":Q", title=indicator.name, format=".2f") for indicator in indicators]
        ],
    )
    
    # Build candles (filtered by brush selection)
    candle_bars = base.mark_bar().encode(
        alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45).scale(domain=brush),
        alt.Y("open:Q", title="Prices"), alt.Y2("close:Q"),
    ).transform_filter(brush)
    candle_rules = base.mark_rule().encode(
        alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45).scale(domain=brush),
        alt.Y("low:Q").scale(zero=False), alt.Y2("high:Q"),
    ).transform_filter(brush)
    
    # Build indicators (filtered by brush selection)
    indicator_lines = [
        base.mark_line(size=2).encode(
            alt.X("date:T"),
            alt.Y(f"{indicator.name}:Q"),
            color=alt.Color('indicator:N', legend=alt.Legend(title="Indicators")),
        ).transform_filter(brush).transform_calculate(indicator=f'"{indicator.name}"').add_params(indicator_selection)
        for indicator in indicators
    ]
    
    # Build volume bars (below price)
    volume_bars = base.mark_bar().encode(
        alt.X("date:T", title="Date"),
        alt.Y("volume:Q", title="Volume").axis(format="~s"),
    ).add_params(brush)  # Attach brush to volume subplot
    
    # Configure subplots
    subplot1 = (
        (candle_bars + candle_rules + alt.layer(*indicator_lines))
        .properties(title=alt.Title(f"{symbol} Candles", fontSize=26), width=1200, height=300)
    )
    subplot2 = (
        volume_bars
        .properties(width=1200, height=100)
    )
    
    # Configure layout to layer candles with volume
    plot = subplot1 & subplot2
    plot = plot.configure_title(fontSize=26).configure_axis(labelFontSize=14, titleFontSize=18).configure_view(strokeWidth=0)
    
    return plot


#------------------------------#
#--- DRAWDOWN -----------------#
#------------------------------#

def iplot_drawdown(data: pl.DataFrame):
    
    # Calculate metrics
    drawdown = 
    max_drawdown = 
    avg_drawdown = 
    
    # Define plot interactions
    selection = alt.selection_point(fields=["category"], bind="legend")
    color_scale = alt.condition(
        selection,
        alt.Color(
            "category:N",
            scale=alt.Scale(
                domain=["Drawdown", "Max. Drawdown", "Avg. Drawdown"],
                range=["#1f77b4", "#d62728", "#2ca02c"]
            ),
            legend=alt.Legend(title="Drawdown Metrics"),
        ),
        alt.value("lightgray"),
    )
    
    # Define base chart
    base = alt.Chart(df).encode(
        alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45),
        tooltip=[
            alt.Tooltip(f"drawdown:Q", title="Drawdown", format='.2%'),
            alt.Tooltip(f"max_drawdown:Q", title="Max. Drawdown", format='.2%'),
            alt.Tooltip(f"avg_drawdown:Q", title="Avg. Drawdown", format='.2%'),
        ],
    )
    
    # Create chart elements
    drawdown = base.mark_area(interpolate="step-after", line=True).encode(
        alt.Y("drawdown:Q", title="Drawdown").axis(format='.2%'),
        color=color_scale,
    ).transform_calculate(category="'Drawdown'")
    max_drawdown = base.mark_line().encode(
        alt.Y("max_drawdown:Q").axis(format='.2%'),
        color=color_scale,
    ).transform_calculate(category="'Max. Drawdown'")
    avg_drawdown = base.mark_line().encode(
        alt.Y("avg_drawdown:Q").axis(format='.2%'),
        color=color_scale,
    ).transform_calculate(category="'Avg. Drawdown'")
    
    # Configure plot
    plot = drawdown + max_drawdown + avg_drawdown
    plot = plot.properties(title=alt.Title(f"Uncompounded Drawdown", fontSize=26), width=1200, height=500)
    plot = plot.configure_axis(labelFontSize=14, titleFontSize=18)
    plot = plot.configure_view(strokeWidth=0)
    plot = plot.add_params(selection)
    
    return plot 


#------------------------------#
#--- HISTOGRAM OF RETURNS -----#
#------------------------------#

def iplot_histogram_of_returns():
    pass