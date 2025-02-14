from typing import List

import plotly.figure_factory as ff
import plotly.graph_objects as go
import polars as pl

from pyquant.portfolio.portfolio_history import PortfolioHistory


class BacktestResults:
    
    def __init__(self, symbols: List[str], df_ohlcv: pl.DataFrame, portfolio_history: PortfolioHistory):
        self.symbols = symbols
        self.df = self.process_results(df_ohlcv, portfolio_history)
        
        
    #------------------------------#
    #--- PROCESSING ---------------#
    #------------------------------#
    
    def process_results(self, df_ohlcv: pl.DataFrame, portfolio_history: PortfolioHistory) -> pl.DataFrame:
        
        # Obtain the joined dataframe
        df_snapshots = pl.DataFrame(portfolio_history._snapshots)
        df_snapshots = df_snapshots.with_columns(pl.col("date").cast(df_ohlcv["date"].dtype))
        df = df_ohlcv.join(df_snapshots, on="date", how="left")
        
        # 
        df = df.with_columns(
            [pl.col(col).fill_null(0) for col in [f"{symbol}_quantity" for symbol in self.symbols]]
        )
        
        # Calculate portfolio value
        df = df.with_columns(
            portfolio_value=pl.col("cash") + sum(pl.col(f"{symbol}_close") * pl.col(f"{symbol}_quantity") for symbol in self.symbols)
        )
        
        # Calculate metrics
        # df = df.with_columns(
        #     portfolio_returns=()
        # )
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