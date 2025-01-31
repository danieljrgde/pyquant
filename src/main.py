import polars as pl
import yfinance as yf

from core.broker import Broker
from core.portfolio import Portfolio
from core.strategy import Backtest, Strategy
from strategies import *


def main():
    
    symbol = yf.symbol("AAPL")
    df = symbol.history(interval="1d", start="2023-01-01", end="2023-12-31")
    data = pl.from_pandas(df.reset_index()).rename(lambda x: "_".join(x.lower().split(" ")))
    
    portfolio = Portfolio(initial_cash=10_000, initial_holdings={})
    broker = Broker(buy_fee=1, sell_fee=1, buy_pct_fee=0.0, sell_pct_fee=0.0)
    
    strategy = BollingerBandsStrategy()
    results = strategy.run(portfolio, broker, data)
    

if __name__ == "__main__":
    main()