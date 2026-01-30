from abc import ABC, abstractmethod
from datetime import datetime
from typing import List

import polars as pl


class DataProvider(ABC):
    @abstractmethod
    def load_ohlcv(self, symbols: List[str], date_start: datetime,
                   date_end: datetime, interval: str) -> pl.DataFrame:
        pass
