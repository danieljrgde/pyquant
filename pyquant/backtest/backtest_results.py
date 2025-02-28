from typing import Dict, List

import altair as alt
import polars as pl

from pyquant.order import OrderSide
from pyquant.portfolio.portfolio_history import PortfolioHistory
from pyquant.utils.metrics import PortfolioReturns, UncompoundedDrawdown

alt.data_transformers.disable_max_rows()


class BacktestResults:
    
    def __init__(self, symbols: List[str], df_ohlcv: pl.DataFrame, portfolio_history: PortfolioHistory):
        
        # Save passed arguments
        self.symbols = symbols
        self.portfolio_history = portfolio_history
        
        # Obtain history dataframes
        self.df_ohlcv = df_ohlcv
        self.df_trades = pl.DataFrame(portfolio_history._trades).with_columns(pl.col("date").cast(self.df_ohlcv["date"].dtype))
        self.df_snapshots = pl.DataFrame(portfolio_history._snapshots).with_columns(pl.col("date").cast(self.df_ohlcv["date"].dtype))
        self.df_dividends = pl.DataFrame(portfolio_history._dividends).with_columns(pl.col("date").cast(self.df_ohlcv["date"].dtype))
        
        # Generate a dataframe with all the information
        df_trades = self._preprocess_trades()
        df_dividends = self._preprocess_dividends()
        df_snapshots = self._preprocess_snapshots()
        self.df = (
            self.df_ohlcv
            .join(df_snapshots, on="date", how="left")
            .join(df_trades, on="date", how="left")
            .join(df_dividends, on="date", how="left")
            .fill_null(0.0)
            .sort("date")
        )
        
    
    
    #------------------------------#
    #--- PREPROCESSING ------------#
    #------------------------------#
    
    def _preprocess_snapshots(self) -> pl.DataFrame:
        return self.df_snapshots
    
    
    def _preprocess_trades(self) -> pl.DataFrame:
        return (self.df_trades.group_by(["date", "symbol"])
            .agg(
                entry_price=pl.when(pl.col("side") == OrderSide.BUY.value).then(pl.col("price")).sum(),
                entry_quantity=pl.when(pl.col("side") == OrderSide.BUY.value).then(pl.col("quantity")).sum(),
                exit_price=pl.when(pl.col("side") == OrderSide.SELL.value).then(pl.col("price")).sum(),
                exit_quantity=pl.when(pl.col("side") == OrderSide.SELL.value).then(pl.col("quantity")).sum(),
                total_commissions=pl.col("total_commissions").sum(),
            )
            .pivot(
                values=["entry_price", "entry_quantity", "exit_price", "exit_quantity", "total_commissions"],
                index="date",
                on="symbol",
                aggregate_function="first",
            )
            .rename(lambda col: f"{col.split("_")[-1]}_{"_".join(col.split("_")[:-1])}" if col != "date" else col)
            .fill_null(0.0)
        )
    
    
    def _preprocess_dividends(self) -> pl.DataFrame:
        return (
            self.df_dividends.group_by(["date", "symbol"])
            .agg(
                dividends_amount=pl.col("amount").sum()
            )
            .pivot(
                values=["dividends_amount"],
                index="date",
                on="symbol",
                aggregate_function="first",
            )
            .rename(lambda col: f"{col}_dividends_amount" if col != "date" else col)
            .fill_null(0.0)
        )

        
    
    #------------------------------#
    #--- PLOTS --------------------#
    #------------------------------#
    
    def plot_candles(self, *args, **kwargs) -> None:
        
        # Obtain dataframe with plotting data
        df = self.df.select(
            pl.col("date"),
            *[pl.col(f"{symbol}_open") for symbol in self.symbols],
            *[pl.col(f"{symbol}_high") for symbol in self.symbols],
            *[pl.col(f"{symbol}_low") for symbol in self.symbols],
            *[pl.col(f"{symbol}_close") for symbol in self.symbols],
            *[pl.col(f"{symbol}_volume") for symbol in self.symbols],
        ).unpivot(index="date").select(
            date=pl.col("date"),
            symbol=pl.col("variable").str.split("_").list[0],
            open=pl.when(pl.col("variable").str.ends_with("_open")).then(pl.col("value")),
            high=pl.when(pl.col("variable").str.ends_with("_high")).then(pl.col("value")),
            low=pl.when(pl.col("variable").str.ends_with("_low")).then(pl.col("value")),
            close=pl.when(pl.col("variable").str.ends_with("_close")).then(pl.col("value")),
            volume=pl.when(pl.col("variable").str.ends_with("_volume")).then(pl.col("value")),
        ).group_by(["date", "symbol"]).agg(
            open=pl.col("open").drop_nulls().first(),
            high=pl.col("high").drop_nulls().first(),
            low=pl.col("low").drop_nulls().first(),
            close=pl.col("close").drop_nulls().first(),
            volume=pl.col("volume").drop_nulls().first(),
        ).sort(["date", "symbol"])
        
        # Define plot interactions
        input_dropdown = alt.binding_select(options=[None] + self.symbols, labels=["All"] + self.symbols, name='Symbol: ')
        selection = alt.selection_point(fields=['symbol'], bind=input_dropdown)
        
        # Define base chart
        base = alt.Chart(data=df).encode(
            alt.X("date:T", title="Date").axis(format="%b %Y", labelAngle=-45),
            color=alt.when("datum.open <= datum.close").then(alt.value("#26A69A")).otherwise(alt.value("#EF5350")),
            opacity=alt.when(selection).then(alt.value(1)).otherwise(alt.value(0)),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip("symbol", title="Symbol"),
                alt.Tooltip(f"open:Q", title="Open", format=".2f"),
                alt.Tooltip(f"high:Q", title="High", format=".2f"),
                alt.Tooltip(f"low:Q", title="Low", format=".2f"),
                alt.Tooltip(f"close:Q", title="Close", format=".2f"),
                alt.Tooltip(f"volume:Q", title="Volume", format=".2f"),
            ],
        )
        
        # Create chart elements
        bar = base.mark_bar().encode(
            alt.Y(f"open:Q", title=f"Prices"),
            alt.Y2(f"close:Q"),
        )
        rule = base.mark_rule().encode(
            alt.Y(f"low:Q").scale(zero=False),
            alt.Y2(f"high:Q"),
        )
        # volume = base.mark_
        
        # Configure plot
        plot = rule + bar
        plot = plot.properties(title=alt.Title(f"Candles", fontSize=26), width=1200, height=500)
        plot = plot.configure_axis(labelFontSize=14, titleFontSize=18)
        # plot = plot.configure_view(strokeWidth=0)
        plot = plot.add_params(selection).transform_filter(selection)
        
        return plot
        
    
    def plot_returns_histogram(self, symbols: List[str] | None = None) -> None:
        
        # Obtain dataframe with plotting data
        symbols = self.symbols if symbols is None else symbols
        df = self.df.select(
            portfolio_returns=PortfolioReturns.expr(symbols),
        )
        
        # Define base chart
        base = alt.Chart(df).encode(
            # tooltip=["portfolio_returns:Q"]
        )
        
        # Create chart elements
        histogram = base.mark_bar().encode(
            alt.X("portfolio_returns:Q", bin=alt.Bin(maxbins=300), title="Portfolio Returns"),
            alt.Y("count()", title="Frequency"),
        )
        density = base.transform_density("portfolio_returns", as_=["portfolio_returns", "density"]).mark_line().encode(
            alt.X("portfolio_returns:Q"),
            alt.Y("density:Q"),
            color=alt.value("#EF5350"),
        )
        
        # Configure plot
        plot = histogram + density
        plot = plot.properties(title=alt.Title(f"Histogram of Portfolio Returns", fontSize=26), width=1200, height=500)
        plot = plot.configure_axis(labelFontSize=14, titleFontSize=18)
        plot = plot.configure_view(strokeWidth=0)
        
        return plot
        
    
    def plot_drawdown(self) -> None:
        
        # Obtain dataframe with plotting data
        df = self.df.select(
            date=pl.col("date"),
            drawdown=UncompoundedDrawdown.expr(self.symbols),
            max_drawdown=UncompoundedDrawdown.expr(self.symbols).min(),
            avg_drawdown=UncompoundedDrawdown.expr(self.symbols).mean(),
        )
        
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
    
    
    def plot_returns_heatmap(self, symbols: List[str], interval) -> None:
        pass
        
        
    
    #------------------------------#
    #--- SUMMARY ------------------#
    #------------------------------#
    
    def summary(self, benchmark_symbol: str, risk_free_rate: float = 0.0):
        pass
    
    
    def generate_summary_pdf(self):
        pass