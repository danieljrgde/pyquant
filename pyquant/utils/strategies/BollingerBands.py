import polars as pl

from strategy import Strategy


class BollingerBandsStrategy(Strategy):        
    
    def set_indicators(self, df: pl.DataFrame) -> pl.DataFrame:
        pass
        
    
    def next(self, row):
        pass