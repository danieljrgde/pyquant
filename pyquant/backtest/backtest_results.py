from typing import List

import plotly.figure_factory as ff
import plotly.graph_objects as go
import polars as pl


class BacktestResults:
    
    def __init__(self, df_ohlcv: pl.DataFrame):
        self.df_ohlcv = df_ohlcv
        self.df_state
    
    
    #------------------------------#
    #--- PLOTS --------------------#
    #------------------------------#
    
    def plot_candles(self, symbol: str, signals: List[str], *args, **kwargs) -> None:
        """_summary_

        Args:
            symbol (str): symbol to 
            signals (List[str]): list of signals to be plotted
        """
        candles = go.Candlestick(
            x=self.df_ohlcv["date"],
            open=self.df_ohlcv[f"{symbol}_open"],
            high=self.df_ohlcv[f"{symbol}_high"],
            low=self.df_ohlcv[f"{symbol}_low"],
            close=self.df_ohlcv[f"{symbol}_close"]
        )
        fig = go.Figure(data=[candles, signals], *args, **kwargs)
        fig.update_layout(xaxis_rangeslider_visible=False)
        fig.show()
        
    
    def plot_returns_histogram(self, symbols: List[str], bin_size: float = 0.2) -> None:
        
        fig = ff.create_distplot(hist_data, symbols, bin_size=bin_size)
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