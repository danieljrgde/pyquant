from typing import List

import polars as pl

from .metric import Metric

#------------------------------#
#--- EXECUTION EFFICIENCY -----#
#------------------------------#

class TotalCommissions(Metric):
    
    @property
    def name(self) -> str:
        return "Total Commissions"
    
    def expr(self) -> pl.Expr:
        pass
    
    

#------------------------------#
#--- DIVIDENDS ----------------#
#------------------------------#

class TotalDividends(Metric):
    
    @property
    def name(self) -> str:
        return "Total Dividends"
    
    def expr(self, symbols: List[str]) -> pl.Expr:
        return pl.sum_horizontal(f"{symbol}_dividends_amount" for symbol in symbols).cum_sum()