from typing import Dict, List

import plotly.figure_factory as ff
import plotly.graph_objects as go
import polars as pl

from pyquant.metrics import PortfolioReturns, PortfolioValue, SharpeRatio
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
            .rename(lambda col: f"{col.split('_')[-1]}_{'_'.join(col.split('_')[:-1])}" if col != "date" else col)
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
    #--- METRICS ------------------#
    #------------------------------#
    
    def calculate_metrics(self, df: pl.DataFrame, risk_free_rate: float | pl.Series = 0.0) -> pl.DataFrame:
        
        df = df.with_columns(
            portfolio_value=PortfolioValue().expr(self.symbols),
            portfolio_returns=PortfolioReturns().expr(self.symbols),
        ).with_columns(
            sharpe_ratio=SharpeRatio().expr(pl.col("portfolio_returns"), 0.0, "1d"),
            # sortino_ratio=SortinoRatio().expr(),
            # max_drawdown=MaxDrawdown().expr(),
            # longest_drawdown=LongestDrawdown().expr()
        )
        
        return df
        
    
    #------------------------------#
    #--- PLOTS --------------------#
    #------------------------------#
    
    def plot_candles(self, symbol: str, signals: List[str] = [], *args, **kwargs) -> None:
        candles = go.Candlestick(
            x=self.df["date"],
            open=self.df[f"{symbol}_open"],
            high=self.df[f"{symbol}_high"],
            low=self.df[f"{symbol}_low"],
            close=self.df[f"{symbol}_close"]
        )
        fig = go.Figure(data=[candles], *args, **kwargs)
        fig.update_layout(xaxis_rangeslider_visible=False)
        fig.show()
        
    
    def plot_returns_histogram(self, symbols: List[str], bin_size: float = 0.2) -> None:
        
        fig = ff.create_distplot(self.df, symbols, bin_size=bin_size)
        fig.show()
        
    
    def plot_returns_heatmap(self, symbols: List[str], interval) -> None:
        
        fig = ff.create_distplot(hist_data, symbols, bin_size=bin_size)
        fig.show()
        
        
    
    #------------------------------#
    #--- SUMMARY ------------------#
    #------------------------------#
    
    def summary(self, benchmark_symbol: str, risk_free_rate: float = 0.0):
        pass
    
    
    def generate_summary_pdf(self):
        pass