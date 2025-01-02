import polars as pl

from core.strategy import Strategy


class BollingerBandsStrategy(Strategy):
    
    def __init__(self):
        super().__init__()
        
    
    def set_indicators(self, df: pl.DataFrame) -> pl.DataFrame:
        return df.with_columns(
            
        )
        
    
    def next(self, row):
        pass