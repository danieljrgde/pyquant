import polars as pl

from .metric import Metric


class Alpha(Metric):
    
    @property
    def name(self) -> str:
        return "Alpha"
    
    def expr(self) -> pl.Expr:
        pass
    

class Beta(Metric):
    
    @property
    def name(self) -> str:
        return "Beta"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class JensensAlpha(Metric):
    
    @property
    def name(self) -> str:
        return "Jensen's Alpha"
    
    def expr(self) -> pl.Expr:
        pass
    

class InfomationRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Information Ratio"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class Correlation(Metric):
    
    @property
    def name(self) -> str:
        return "Correlation"
    
    def expr(self) -> pl.Expr:
        pass