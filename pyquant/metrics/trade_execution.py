import polars as pl

from .metric import Metric

#------------------------------#
#--- TRADE STATISTICS ---------#
#------------------------------#

class NumberOfTrades(Metric):
    
    @property
    def name(self) -> str:
        return "Number of Trades"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class AverageHoldingPeriod(Metric):
    
    @property
    def name(self) -> str:
        return "Average Holding Period"
    
    def expr(self) -> pl.Expr:
        pass


class WinRate(Metric):
    
    @property
    def name(self) -> str:
        return "Win Rate"
    
    def expr(self) -> pl.Expr:
        pass
    

class WinLossRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Win Loss Ratio"
    
    def expr(self) -> pl.Expr:
        pass
    

class Expectancy(Metric):
    
    @property
    def name(self) -> str:
        return "Expectancy"
    
    def expr(self) -> pl.Expr:
        pass
    

class RMultiple(Metric):
    
    @property
    def name(self) -> str:
        return "R-Multiple"
    
    def expr(self) -> pl.Expr:
        pass



#------------------------------#
#--- POSITION MANAGEMENT ------#
#------------------------------#

class ExposureTime(Metric):
    
    @property
    def name(self) -> str:
        return "Exposure Time"
    
    def expr(self) -> pl.Expr:
        pass
    

class PositionSizing(Metric):
    
    @property
    def name(self) -> str:
        return "Position Sizing"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class KellyCriterion(Metric):
    
    @property
    def name(self) -> str:
        return "Kelly Criterion"
    
    def expr(self) -> pl.Expr:
        pass