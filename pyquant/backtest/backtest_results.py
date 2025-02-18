from typing import List

import plotly.figure_factory as ff
import plotly.graph_objects as go
import polars as pl

from pyquant.metrics import PortfolioReturns, PortfolioValue, SharpeRatio
from pyquant.portfolio.portfolio_history import PortfolioHistory


class BacktestResults:
    
    def __init__(self, symbols: List[str], df_ohlcv: pl.DataFrame, portfolio_history: PortfolioHistory):
        
        #
        self.symbols = symbols
        self.df_ohlcv = df_ohlcv
        
        # Convert portfolio history attributes to DataFrames
        self.df_trades = pl.DataFrame(portfolio_history._trades) if portfolio_history._trades else pl.DataFrame()
        self.df_snapshots = pl.DataFrame(portfolio_history._snapshots) if portfolio_history._snapshots else pl.DataFrame()
        self.df_dividends = pl.DataFrame(portfolio_history._dividends) if portfolio_history._dividends else pl.DataFrame()
        self.df_stock_splits = pl.DataFrame(portfolio_history._stock_splits) if portfolio_history._stock_splits else pl.DataFrame()
        
        #
        self.df_trades = pl.DataFrame(portfolio_history._trades)
        self.df_dividends = pl.DataFrame(portfolio_history._dividends)
        self.df_stock_splits = pl.DataFrame(portfolio_history._stock_splits)
        self.df_snapshots = pl.DataFrame(portfolio_history._snapshots).with_columns(pl.col("date").cast(df_ohlcv["date"].dtype))
        self.df = df_ohlcv.join(self.df_snapshots, on="date", how="left").with_columns(
            [pl.col(col).fill_null(0) for col in [f"{symbol}_quantity" for symbol in self.symbols]]
        )
        
        del self.df_ohlcv, self.df_snapshots
        
        
    #------------------------------#
    #--- METRICS ------------------#
    #------------------------------#
    
    def calculate_metrics(self, risk_free_rate: float = 0.0) -> pl.DataFrame:
        
        df = self.df.with_columns(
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