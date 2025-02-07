from datetime import datetime
from typing import Any, List

import polars as pl
import yfinance as yf
from tqdm import tqdm

from broker.broker import Broker
from portfolio import Portfolio
from strategy import Strategy
from strategy_results import StrategyResults


class Backtest:
    
    def __init__(self, strategy: Strategy, portfolio: Portfolio, broker: Broker):
        self.strategy = strategy
        self.portfolio = portfolio
        self.broker = broker
    
    
    
    #------------------------------#
    #--- LOAD OHLCV ---------------#
    #------------------------------#
    
    @staticmethod
    def load_ohlcv(symbols: List[str], date_start: datetime, date_end: datetime, granularity):
        dfs = []
        for symbol in symbols:
            ticker = yf.Ticker(symbol)
            df = ticker.history(interval=granularity, start=date_start, end=date_end).reset_index()
            df = pl.from_pandas(df)
            df = df.rename(lambda x: f"{symbol}_" + "_".join(x.lower().split(" "))).rename({ f"{symbol}_date": "date" })
            dfs.append(df)
        return pl.concat(dfs, how="align")
        
    
    
    #------------------------------#
    #--- RUN ----------------------#
    #------------------------------#
    
    def run(self, symbols, date_start, date_end, granularity, data: Any = None) -> None:
        
        # History
        state_history = [self.get_state()]
        
        # Load and preprocess ohlcv data
        df_ohlcv = self.load_ohlcv(symbols, date_start, date_end, granularity)
        df_ohlcv = self.strategy.generate_signals(df_ohlcv, symbols)
        
        # Iterate over data
        for i, ohlcv in tqdm(enumerate(df_ohlcv.iter_rows(named=True)), desc="Backtesting Strategy", total=len(data)):
            
            # Handle stock splits and dividends
            for symbol in symbols:
                if ohlcv.get(f"{symbol}_dividends"):
                    self.portfolio.collect_dividends(symbol, ohlcv[f"{symbol}_dividends"], ohlcv["timestamp"])
                if ohlcv.get(f"{symbol}_stock_splits"):
                    self.portfolio.handle_stock_split(symbol, ohlcv[f"{symbol}_stock_splits"], ohlcv["timestamp"])
            
            # Get the orders based on the strategy
            orders = self.strategy.next(ohlcv, state)
            
            # Place orders to the broker
            self.broker.place_orders(orders)
            
            # Execute valid orders
            self.broker.execute_orders(ohlcv, self.portfolio)
            
            # Add current state to history
            state = self.get_state(self.portfolio)
            state_history.append(state)
        
        return StrategyResults()
    
    
    
    #------------------------------#
    #--- OPTIMIZE -----------------#
    #------------------------------#
    
    def optimize(self):
        pass