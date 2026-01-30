from datetime import datetime
from typing import List

from tqdm import tqdm

from pyquant.backtest.backtest_results import BacktestResults
from pyquant.broker import Broker
from pyquant.data import DataProvider, YFinanceProvider
from pyquant.portfolio import Portfolio
from pyquant.strategy import Strategy


class Backtest:

    def __init__(self, strategy: Strategy, portfolio: Portfolio, broker: Broker,
                 data_provider: DataProvider | None = None):
        self.strategy = strategy
        self.portfolio = portfolio
        self.broker = broker
        self.data_provider = data_provider if data_provider else YFinanceProvider()
        
    
    
    #------------------------------#
    #--- RUN ----------------------#
    #------------------------------#
    
    def run(self, symbols: List[str], date_start: datetime, date_end: datetime, interval: str) -> None:

        # Load and preprocess ohlcv
        df_ohlcv = self.data_provider.load_ohlcv(symbols, date_start, date_end, interval)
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
            trades = self.broker.execute_orders(ohlcv, self.portfolio.cash, self.portfolio.holdings)
            self.portfolio.update(trades)
            
            # Register portfolio snapshot
            self.portfolio.history.record_snapshot(ohlcv["date"], self.portfolio.cash, self.portfolio.holdings)
                    
        return BacktestResults(symbols, df_ohlcv, self.portfolio.history)