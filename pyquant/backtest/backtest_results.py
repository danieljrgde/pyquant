from typing import Dict, List

import altair as alt
import polars as pl

from pyquant.metrics import PortfolioReturns, UncompoundedDrawdown
from pyquant.order import OrderSide
from pyquant.portfolio.portfolio_history import PortfolioHistory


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
    
    def plot_candles(self, symbol: str, indicators: List[str] = [], *args, **kwargs) -> None:
        
        # Obtain dataframe with plotting data
        df = self.df.select(
            pl.col("date"),
            *[pl.col(f"{symbol}_open") for symbol in self.symbols],
            *[pl.col(f"{symbol}_high") for symbol in self.symbols],
            *[pl.col(f"{symbol}_low") for symbol in self.symbols],
            *[pl.col(f"{symbol}_close") for symbol in self.symbols],
            *[pl.col(f"{symbol}_volume") for symbol in self.symbols],
        )
        
        # Define plot interactions
        
        # Define base chart
        base = alt.Chart(data=df).encode(
            alt.X("date:T").axis(format="%b %Y", labelAngle=-45),
            color=alt.when(f"datum.{symbol}_open <= datum.{symbol}_close").then(alt.value("#26A69A")).otherwise(alt.value("#EF5350")),
            tooltip=[
                alt.Tooltip("date:T", title="Date"),
                alt.Tooltip(f"{symbol}_open:Q", title="Open", format=".2f"),
                alt.Tooltip(f"{symbol}_high:Q", title="High", format=".2f"),
                alt.Tooltip(f"{symbol}_low:Q", title="Low", format=".2f"),
                alt.Tooltip(f"{symbol}_close:Q", title="Close", format=".2f"),
                alt.Tooltip(f"{symbol}_volume:Q", title="Volume", format=".2f"),
            ],
        )
        
        # Create chart elements
        bar = base.mark_bar().encode(
            alt.Y(f"{symbol}_open:Q", title=f"Prices"),
            alt.Y2(f"{symbol}_close:Q"),
        )
        rule = base.mark_rule().encode(
            alt.Y(f"{symbol}_low:Q").scale(zero=False),
            alt.Y2(f"{symbol}_high:Q"),
        )
        
        # Configure plot
        plot = rule + bar
        plot = plot.properties(title=alt.Title(f"{symbol} Candles", fontSize=26), width=1200, height=500)
        plot = plot.configure_axis(labelFontSize=14, titleFontSize=18)
        plot = plot.configure_view(strokeWidth=0)
        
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
        
    
    def plot_drawdown(self, symbols: List[str]) -> None:
        
        # Obtain dataframe with plotting data
        symbols = self.symbols if symbols is None else symbols
        df = self.df.select(
            date=pl.col("date"),
            drawdown=UncompoundedDrawdown.expr(symbols),
            max_drawdown=UncompoundedDrawdown.expr(symbols).min(),
            avg_drawdown=UncompoundedDrawdown.expr(symbols).mean(),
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
        )
        max_drawdown = base.mark_line().encode(
            alt.Y("max_drawdown:Q").axis(format='.2%'),
        )
        avg_drawdown = base.mark_line().encode(
            alt.Y("avg_drawdown:Q").axis(format='.2%'),
        )
        
        # Configure plot
        plot = drawdown + max_drawdown + avg_drawdown
        plot = plot.properties(title=alt.Title(f"Uncompounded Drawdown", fontSize=26), width=1200, height=500)
        plot = plot.configure_axis(labelFontSize=14, titleFontSize=18)
        plot = plot.configure_view(strokeWidth=0)
        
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