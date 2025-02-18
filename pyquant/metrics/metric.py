from abc import ABC, abstractmethod

import polars as pl

#------------------------------#
#--- BASE METRIC --------------#
#------------------------------#

class Metric(ABC):
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        pass
    
    @abstractmethod
    def expr(self, *args, **kwargs) -> pl.Expr:
        pass