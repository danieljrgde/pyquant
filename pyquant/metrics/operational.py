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
    

class TurnoverRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Turnover Ratio"
    
    def expr(self) -> pl.Expr:
        pass


#------------------------------#
#--- DIVIDENDS ----------------#
#------------------------------#

class TotalDividends(Metric):
    
    @property
    def name(self) -> str:
        return "Total Dividends"
    
    def expr(self) -> pl.Expr:
        pass


class DividendReinvestmentImpact(Metric):
    
    @property
    def name(self) -> str:
        return "Dividend Reinvestment Impact"
    
    def expr(self) -> pl.Expr:
        pass