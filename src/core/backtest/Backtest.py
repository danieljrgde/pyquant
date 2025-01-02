import polars as pl
from tqdm import tqdm

from core.broker import Broker
from core.portfolio import Portfolio
from core.strategy import Strategy


class Backtest:
    
    
    def __init__(self, strategy: Strategy, portfolio: Portfolio, broker: Broker, df: pl.DataFrame, risk_free_rate: float = 0.0):
        
        #
        self.strategy = strategy
        self.portfolio = portfolio
        self.broker = broker
        self.df = df
        self.risk_free_rate = risk_free_rate
        
    
    
    #------------------------------#
    #--- RUN ----------------------#
    #------------------------------#
    
    def run(self):
        self.df = self.strategy.set_indicators(self.df)
        for row in tqdm(self.df.iter_rows(named=True)):
            self.strategy.next(row)
            self.broker.fill_orders()
            
    
    
    #------------------------------#
    #--- PERFORMANCE METRICS ------#
    #------------------------------#
    
    def calculate_net_profit(self):
        profit = sum(trade.price * trade.size * (1 if trade.side == "sell" else -1) for trade in self.broker.trades)
        return profit
    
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
    
    def summary(self):
        pass
    
    
    def generate_summary_pdf(self):
        pass