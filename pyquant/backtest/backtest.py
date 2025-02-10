from datetime import datetime
from typing import List, Dict

import polars as pl
import yfinance as yf
from broker.broker import Broker
from portfolio import Portfolio
from strategy import Strategy
from pyquant.backtest.backtest_results import BacktestResults
from tqdm import tqdm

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
    
    def run(self, symbols: List[str], date_start: datetime, date_end: datetime, granularity) -> None:
        
        # History
        state_history = []
        state_history.append({ "date": date_start, "cash": self.portfolio.cash, })
        
        # Load and preprocess ohlcv
        df_ohlcv = self.load_ohlcv(symbols, date_start, date_end, granularity)
        df_ohlcv = self.strategy.generate_signals(df_ohlcv, symbols)
        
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
            
            # Add current state to history
            state_history.append(self._get_state(ohlcv, state_history))
        
        return BacktestResults(df_ohlcv)
    
    
    #------------------------------#
    #--- STATE --------------------#
    #------------------------------#
    
    def _get_state(self, ohlcv, state_history) -> Dict:
        
        #
        date = ohlcv["date"]
        
        # Portfolio
        cash = self.portfolio.cash
        portfolio_value = self.portfolio.get_portfolio_value(ohlcv)
        
        # 
        returns = [ state["portfolio_value"] for state in state_history ]
        
        # Performance metrics
        cumulative_return = CumulativeReturn.calculate()
        annual_return = 
        monthly_return = 
        daily_return = 
        sharpe_ratio = 
        sortino_ratio = 
        omega_ratio = 
        calmar_ratio = 
        best_day = 
        worst_day = 
        best_month = 
        worst_month = 
        best_year = 
        worst_year = 
        
        return {
            # 
            "date": ohlcv["date"],
            
            # Portfolio
            "cash": self.portfolio.cash,
            "portfolio_value": self.portfolio.get_portfolio_value(ohlcv),
            
            # Performance metrics
            "cumulative_return": cumulative_return,
            "annual_return": annual_return,
            "monthly_return": monthly_return,
            "daily_return": daily_return,
            "sharpe_ratio": sharpe_ratio,
            "sortino_ratio": sortino_ratio,
            "omega_ratio": omega_ratio,
            "calmar_ratio": calmar_ratio,
            "best_day": best_day,
            "worst_day": worst_day,
            "best_month": best_month,
            "worst_month": worst_month,
            "best_year": best_year,
            "worst_year": worst_year,
            
            # Risk metrics
            "": "",
            
        }
    
    
    
    #------------------------------#
    #--- OPTIMIZE -----------------#
    #------------------------------#
    
    def optimize(self):
        pass