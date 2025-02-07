from decimal import Decimal
from typing import Dict, List

import polars as pl

from order import Order
from trade import Trade

# https://portfoliometrics.net/metric-definitions#Worst%20Day


class StrategyResults:
    
    def __init__(self, data: pl.DataFrame, state_history: List[Dict], order_history: List[Order], trade_history: List[Trade], dividend_history: List[Dict], stock_split_history: List[Dict]) -> None:
        self.data = data
        self.state_history = state_history
        self.order_history = order_history
        self.trade_history = trade_history
        self.dividend_history = dividend_history
        self.stock_split_history = stock_split_history
        
    
    
    #------------------------------#
    #--- HELPER METHODS -----------#
    #------------------------------#
    
    
    #------------------------------#
    #--- PERFORMANCE METRICS ------#
    #------------------------------#
    
    def calculate_cumulative_return(self) -> Decimal:
        pass
    
    def calculate_cagr(self) -> Decimal:
        pass
    
    def calculate_annual_return(self) -> Decimal:
        pass
    
    def calculate_monthly_return(self) -> Decimal:
        pass
    
    def calculate_daily_return(self) -> Decimal:
        pass
    
    def calculate_sharpe_ratio(self) -> Decimal:
        pass
    
    def calculate_sortino_ratio(self) -> Decimal:
        pass
    
    def calculate_omega_ratio(self) -> Decimal:
        pass
    
    def calculate_calmar_ratio(self) -> Decimal:
        pass
    
    def calculate_best_day(self) -> Decimal:
        pass
    
    def calculate_worst_day(self) -> Decimal:
        pass
    
    def calculate_best_month(self) -> Decimal:
        pass
    
    def calculate_worst_month(self) -> Decimal:
        pass
    
    def calculate_best_year(self) -> Decimal:
        pass
    
    def calculate_worst_year(self) -> Decimal:
        pass
    
    def calculate_mtd_return(self) -> Decimal:
        pass
    
    def calculate_3m_return(self) -> Decimal:
        pass
    
    def calculate_6m_return(self) -> Decimal:
        pass
    
    def calculate_ytd_return(self) -> Decimal:
        pass
    
    def calculate_1y_return(self) -> Decimal:
        pass
    
    def calculate_3y_return(self) -> Decimal:
        pass
    
    def calculate_5y_return(self) -> Decimal:
        pass
    
    def calculate_10y_return(self) -> Decimal:
        pass
    
    def calculate_moment_of_return(self) -> Decimal:
        pass
    
    def calculate_realied_pnl(self) -> Decimal:
        pass
    
    def calculate_unrealized_pnl(self) -> Decimal:
        pass
    
    def calculate_win_rate(self) -> Decimal:
        pass
    
    def calculate_total_dividends_received(self) -> Decimal:
        pass
    
    def calculate_dividend_yield(self) -> Decimal:
        pass
    
    def calculate_annualized_dividend_growth(self) -> Decimal:
        pass
    
    
    
    #------------------------------#
    #--- RISK METRICS -------------#
    #------------------------------#
    
    def calculate_annualized_volatility(self) -> Decimal:
        pass
    
    def calculate_max_drawdown(self) -> Decimal:
        pass
    
    def calculate_longest_drawdown(self) -> Decimal:
        pass
    
    def calculate_cvar(self) -> Decimal:
        pass
    
    def calculate_risk_of_ruin(self) -> Decimal:
        pass
    
    def calculate_kelly_criterion(self) -> Decimal:
        pass
    
    def calculate_recovery_factor(self) -> Decimal:
        pass
    
    def calculate_ulcer_index(self) -> Decimal:
        pass
    
    def calculate_serenity_ratio(self) -> Decimal:
        pass
    
    def calculate_skewness(self) -> Decimal:
        pass
    
    def calculate_kurtosis(self) -> Decimal:
        pass
    
    
    #------------------------------#
    #--- COMPARISSON METRICS ------#
    #------------------------------#
    
    def calculate_alpha(self) -> Decimal:
        pass
    
    def calculate_beta(self) -> Decimal:
        pass
    
    def calculate_correlation(self) -> Decimal:
        pass
    
    def calculate_information_ratio(self) -> Decimal:
        pass
    
    def calculate_treynor_ratio(self) -> Decimal:
        pass
    
    def calculate_modigliani_ratio(self) -> Decimal:
        pass
    
    def calculate_tracking_error(self) -> Decimal:
        pass
    
    def calculate_jensen_alpha(self) -> Decimal:
        pass

    
    
    #------------------------------#
    #--- PLOTS --------------------#
    #------------------------------#
    
    def plot_candles(self, symbol: str):
        pass
    
    def plot_histogram_of_returns(self):
        pass
    
    
    
    #------------------------------#
    #--- TABLES -------------------#
    #------------------------------#
    
    
    
    
    #------------------------------#
    #--- SUMMARY ------------------#
    #------------------------------#
    
    def summary(self, benchmark_symbol: str, risk_free_rate: float = 0.0):
        pass
    
    
    def generate_summary_pdf(self):
        pass