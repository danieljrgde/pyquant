from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List

import polars as pl
from tqdm import tqdm

from core.broker import Broker
from core.order import Order
from core.portfolio import Portfolio
from core.trade import Trade


@dataclass
class StrategyResults:
    state_history: List[Dict]
    order_history: List[Order]
    trade_history: List[Trade]
    dividend_history: List[Dict]
    stock_split_history: List[Dict]
    
    
    #------------------------------#
    #--- PERFORMANCE METRICS ------#
    #------------------------------#
    
    def calculate_net_profit(self):
        pass
    
    def calculate_annual_return(self):
        pass
    
    def calculate_annual_volatility(self):
        pass
    
    def calculate_sharpe_ratio(self):
        pass
    
    def calculate_calmar_ratio(self):
        pass
    
    def calculate_stability(self):
        pass
    
    def calculate_max_drawdown(self):
        pass
    
    def calculate_omega_ratio(self):
        pass
    
    def calculate_sortino_ratio(self):
        pass
    
    def calculate_skewness(self):
        pass
    
    def calculate_kurtosis(self):
        pass
    
    def calculate_alpha(self):
        pass
    
    def calculate_beta(self):
        pass
    
    def calculate_moment_of_return(self):
        pass
    
    def calculate_realied_pnl(self):
        pass
    
    def calculate_unrealized_pnl(self):
        pass
    
    
    
    #------------------------------#
    #--- PLOT ---------------------#
    #------------------------------#
    
    def plot_candles(self):
        pass
    
    def plot_histogram_of_returns(self):
        pass
    
    
    #------------------------------#
    #--- SUMMARY ------------------#
    #------------------------------#
    
    def summary(self, risk_free_rate: float = 0.0):
        pass
    
    
    def generate_summary_pdf(self):
        pass






class Strategy(ABC):
    
    SYMBOL_COL_SUFFIXES = ["open", "high", "low", "close", "volume", "dividends", "stock_splits"]
    
    
    def __init__(self) -> None:
        pass
        
    
    #------------------------------#
    #--- ABSTRACT METHODS ---------#
    #------------------------------#
    
    @abstractmethod
    def generate_signals(self, data: pl.DataFrame, symbols: List[str]) -> pl.DataFrame:
        pass
    
    
    @abstractmethod
    def next(self, data_row: Dict, state: Dict) -> List[Order]:
        pass
    
    
    
    #------------------------------#
    #--- STATE --------------------#
    #------------------------------#
    
    def get_state(self, row: Dict, portfolio: Portfolio) -> Dict[str, Decimal]:
        return {
            **row,
            "cash": portfolio.cash,
            "holdings_value": "",
            "portfolio_value": "",
            "cum_total_fees": "",
        }
        
    
    
    #------------------------------#
    #--- RUN ----------------------#
    #------------------------------#
    
    def run(self, portfolio: Portfolio, broker: Broker, data: pl.DataFrame, symbols: List[str]):
        
        # Validate data
        if len(symbols) == 0: raise ValueError("At least one symbol should be included in the strategy.")
        if data.is_empty(): raise ValueError("Input data cannot be empty.")
        if not set(data.columns).issuperset(set([f"{symbol}_{suffix}" for symbol in symbols for suffix in self.SYMBOL_COL_SUFFIXES])): raise ValueError(f"Each symbol should have their respective {''.join(self.SYMBOL_COL_SUFFIXES)} columns.")
        if "date" not in data.columns: raise ValueError("Data is missing the 'date' column.")
       
        # History
        state_history = []
        
        # Preprocess data and generate initial signals
        data = self.generate_signals(data, symbols)
        
        # Add initial state to history
        state = self.get_state()
        state_history.append(state)
        
        # Iterate over data
        for i, data_row in tqdm(enumerate(data.iter_rows(named=True)), desc="Backtesting Strategy", total=len(data)):
            
            # Handle stock splits and dividends
            for symbol in symbols:
                if data_row.get(f"{symbol}_dividends"):
                    portfolio.collect_dividends(symbol, data_row[f"{symbol}_dividends"], data_row["timestamp"])
                if data_row.get(f"{symbol}_stock_splits"):
                    portfolio.handle_stock_split(symbol, data_row[f"{symbol}_stock_splits"], data_row["timestamp"])
            
            # Get the orders based on the strategy
            orders = self.next(data_row, state)
            
            # Execute the orders
            broker.handle_orders(orders, portfolio, data_row)
            
            # Add current state to history
            state = self.get_state(data_row, portfolio)
            state_history.append(state)
        
        return StrategyResults()
    
    

    #------------------------------#
    #--- OPTIMIZE -----------------#
    #------------------------------#
    
    def optimize(self):
        pass
            
    
    