import polars as pl

from .metric import Metric

#------------------------------#
#--- DRAWDOWN -----------------#
#------------------------------#

class MaxDrawdown(Metric):
    
    @property
    def name(self) -> str:
        return "Max Drowdon"
    
    def expr(self) -> pl.Expr:
        pass
    

class AverageDrawdown(Metric):
    
    @property
    def name(self) -> str:
        return "Average Drowdon"
    
    def expr(self) -> pl.Expr:
        pass
    

class LongestDrawdown(Metric):
    
    @property
    def name(self) -> str:
        return "Longest Drowdon"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class UlcerIndex(Metric):
    
    @property
    def name(self) -> str:
        return "Ulcer Index"
    
    def expr(self) -> pl.Expr:
        pass
    

class UlcerIndex(Metric):
    
    @property
    def name(self) -> str:
        return "Ulcer Index"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class RecoveryFactor(Metric):
    
    @property
    def name(self) -> str:
        return "Recovery Factor"
    
    def expr(self) -> pl.Expr:
        pass
    
    

#------------------------------#
#--- VOLATILITY ---------------#
#------------------------------#

class ReturnsSTD(Metric):
    
    @property
    def name(self) -> str:
        return "Standard Deviation of Returns"
    
    def expr(self) -> pl.Expr:
        pass
    

class AnnualizedVolatility(Metric):
    
    @property
    def name(self) -> str:
        return "Annualized Volatility"
    
    def expr(self) -> pl.Expr:
        pass
    

class DownsideDeviation(Metric):
    
    @property
    def name(self) -> str:
        return "Downside Deviation"
    
    def expr(self) -> pl.Expr:
        pass
    

class Skewness(Metric):
    
    @property
    def name(self) -> str:
        return "Skewness"
    
    def expr(self) -> pl.Expr:
        pass
    

class Kurtosis(Metric):
    
    @property
    def name(self) -> str:
        return "Kurtosis"
    
    def expr(self) -> pl.Expr:
        pass
    
    

#------------------------------#
#--- TAIL RISK ----------------#
#------------------------------#
    
class VaR(Metric):
    
    @property
    def name(self) -> str:
        return "Value at Risk (VaR)"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class CVaR(Metric):
    
    @property
    def name(self) -> str:
        return "Conditional Value at Risk (VaR)"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class TailRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Tail Ratio"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class RiskOfRuin(Metric):
    
    @property
    def name(self) -> str:
        return "Risk of Ruin"
    
    def expr(self) -> pl.Expr:
        pass