import polars as pl
import yfinance as yf

from pyquant.backtest import Backtest
from pyquant.broker import (Broker, FixedCommission, PercentageCommission,
                            VolatilitySpread, VolumeBasedSlippage)
from pyquant.portfolio import Portfolio
from pyquant.strategy import Strategy
from pyquant.utils.strategies import *


def main():
    
    # Data
    symbol = yf.symbol("AAPL")
    df = symbol.history(interval="1d", start="2023-01-01", end="2023-12-31")
    data = pl.from_pandas(df.reset_index()).rename(lambda x: "_".join(x.lower().split(" ")))
    
    # Broker
    slippage = VolumeBasedSlippage()
    spread = VolatilitySpread()
    commissions = [ PercentageCommission(0.01, 0.01), FixedCommission(1, 1) ]
    broker = Broker(spread, slippage, commissions)
    
    # Portfolio
    portfolio = Portfolio(initial_cash=10_000, initial_holdings={})
    
    # Strategy
    strategy = BollingerBandsStrategy()
    
    # Backtesting
    backtester = Backtest(strategy, portfolio, broker)
    results = backtester.run(["AAPL"], "2015-01-01", "2024-12-31", "1d")
    

if __name__ == "__main__":
    main()