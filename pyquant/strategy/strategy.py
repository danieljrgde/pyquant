from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, List

import polars as pl
from order import Order


class Strategy(ABC):
        
    
    #------------------------------#
    #--- ABSTRACT METHODS ---------#
    #------------------------------#
    
    @abstractmethod
    def generate_signals(self, symbols: List[str], ohlcv: pl.DataFrame) -> pl.DataFrame:
        pass
    
    
    @abstractmethod
    def next(self, symbols: List[str], ohlcv: Dict, prev_ohlcvs: pl.DataFrame, cash: Decimal, holdings: Dict[str, Decimal]) -> List[Order]:
        pass