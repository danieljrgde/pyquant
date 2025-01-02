import polars as pl
import yfinance as yf

from core.backtest import Backtest
from core.broker import Broker
from core.portfolio import Portfolio
from core.strategy import Strategy
from strategies import *


def main():
    
    ticker = yf.Ticker("AAPL")
    df = ticker.history(interval="1d", start="2023-01-01", end="2023-12-31")
    df = pl.from_pandas(df.reset_index()).rename(lambda x: "_".join(x.lower().split(" ")))
    
    strategy = BollingerBandsStrategy()
    portfolio = Portfolio(initial_cash=10_000, initial_assets=[])
    broker = Broker(buy_fee=1, sell_fee=1, buy_pct_fee=0.0, sell_pct_fee=0.0)
    
    backtest = Backtest(strategy=strategy, portfolio=portfolio, broker=broker, df=df, risk_free_rate=0.0)
    backtest.run()
    

if __name__ == "__main__":
    main()