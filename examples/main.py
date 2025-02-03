import polars as pl
import yfinance as yf

from core.broker.broker import Broker
from core.broker.commission import FixedCommission, PercentageCommission
from core.broker.slippage import VolumeBasedSlippage
from core.broker.spread import VolatilitySpread
from core.portfolio import Portfolio
from core.strategy import Backtest, Strategy
from strategies import *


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
    results = strategy.run(portfolio, broker, data)
    

if __name__ == "__main__":
    main()