from abc import ABC, abstractmethod
from typing import Dict, List

import polars as pl
from order import Order


class Strategy(ABC):
    
    
    def __init__(self, metrics):
        pass
        
    
    #------------------------------#
    #--- ABSTRACT METHODS ---------#
    #------------------------------#
    
    @abstractmethod
    def generate_signals(self, symbols: List[str], ohlcv: pl.DataFrame) -> pl.DataFrame:
        pass
    
    
    @abstractmethod
    def next(self, symbols: List[str], ohlcv: Dict, prev_ohlcvs: pl.DataFrame, cash: float, holdings: Dict[str, float]) -> List[Order]:
        pass