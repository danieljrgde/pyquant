from abc import ABC, abstractmethod
from typing import List

import polars as pl

# https://www.incrediblecharts.com/indicators/technical-indicators.php
#https://github.com/nardew/talipp

#------------------------------#
#--- BASE INDICATOR -----------#
#------------------------------#

class TechnicalIndicator(ABC):
    
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError("")
    
    @abstractmethod
    def expr(self) -> pl.Expr:
        raise NotImplementedError("")


#------------------------------#
#--- MOVING AVERAGES ----------#
#------------------------------#

class MovingAverage(TechnicalIndicator):
    
    def __init__(self, window_size: int) -> None:
        self.window_size = window_size
        
    @property
    def name(self) -> str:
        return f"MA {self.window_size}"
        
    def expr(self, col: pl.Expr) -> pl.Expr:
        return col.rolling_mean(window_size=self.window_size, min_samples=1)
    
    
class ExponentialMovingAverage(TechnicalIndicator):

    def __init__(self, span: int) -> None:
        self.span = span
        
    @property
    def name(self) -> str:
        return f"EMA {self.span}"

    def expr(self, col: pl.Expr) -> pl.Expr:
        return col.ewm_mean(span=self.span, min_samples=1)
        



#------------------------------#
#--- BOLLINGER BANDS ----------#
#------------------------------#

#------------------------------#
#--- STRENGTH -----------------#
#------------------------------#



#------------------------------#
#--- MASS ---------------------#
#------------------------------#


#------------------------------#
#--- MOMENTUM -----------------#
#------------------------------#