from datetime import datetime
from typing import Dict, List

import polars as pl
import yfinance as yf
from tqdm import tqdm

from pyquant.backtest.backtest_results import BacktestResults
from pyquant.broker import Broker
from pyquant.portfolio import Portfolio
from pyquant.strategy import Strategy


class Backtest:
    
    def __init__(self, strategy: Strategy, portfolio: Portfolio, broker: Broker):
        self.strategy = strategy
        self.portfolio = portfolio
        self.broker = broker
    
    
    
    #------------------------------#
    #--- LOAD OHLCV ---------------#
    #------------------------------#
    
    @staticmethod
    def load_ohlcv(symbols: List[str], date_start: datetime, date_end: datetime, interval):
        dfs = []
        for symbol in symbols:
            ticker = yf.Ticker(symbol)
            df = ticker.history(interval=interval, start=date_start, end=date_end).reset_index()
            df = pl.from_pandas(df)
            df = df.rename(lambda x: f"{symbol}_" + "_".join(x.lower().split(" "))).rename({ f"{symbol}_date": "date" })
            dfs.append(df)
        return pl.concat(dfs, how="align")
        
    
    
    #------------------------------#
    #--- RUN ----------------------#
    #------------------------------#
    
    def run(self, symbols: List[str], date_start: datetime, date_end: datetime, interval) -> None:
        
        # Load and preprocess ohlcv
        df_ohlcv = self.load_ohlcv(symbols, date_start, date_end, interval)
        df_ohlcv = self.strategy.generate_signals(symbols, df_ohlcv)
        
        # Iterate over ohlcv
        for i, ohlcv in tqdm(enumerate(df_ohlcv.iter_rows(named=True)), desc="Backtesting Strategy", total=len(df_ohlcv)):
            
            # Handle stock splits and dividends
            for symbol in symbols:
                if ohlcv.get(f"{symbol}_dividends"):
                    self.portfolio.collect_dividends(symbol, ohlcv[f"{symbol}_dividends"], ohlcv["date"])
                if ohlcv.get(f"{symbol}_stock_splits"):
                    self.portfolio.handle_stock_split(symbol, ohlcv[f"{symbol}_stock_splits"], ohlcv["date"])
            
            # Get & place strategy's orders
            orders = self.strategy.next(symbols, ohlcv, df_ohlcv[:i], self.portfolio.cash, self.portfolio.holdings)
            self.broker.place_orders(orders)
            
            # Execute valid orders
            self.broker.execute_orders(ohlcv, self.portfolio)
            
            # Register portfolio snapshot
            self.portfolio.history.record_snapshot(ohlcv["date"], self.portfolio.cash, self.portfolio.holdings)
                    
        return BacktestResults(symbols, df_ohlcv, self.portfolio.history)