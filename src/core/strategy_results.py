from dataclasses import dataclass
from typing import Dict, List

from core.order import Order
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
    #--- PLOTS --------------------#
    #------------------------------#
    
    def plot_candles(self):
        pass
    
    def plot_histogram_of_returns(self):
        pass
    
    
    
    #------------------------------#
    #--- TABLES -------------------#
    #------------------------------#
    
    
    
    
    #------------------------------#
    #--- SUMMARY ------------------#
    #------------------------------#
    
    def summary(self, risk_free_rate: float = 0.0):
        pass
    
    
    def generate_summary_pdf(self):
        pass