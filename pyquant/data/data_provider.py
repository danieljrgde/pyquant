from abc import ABC, abstractmethod
from datetime import datetime

import polars as pl


class DataProvider(ABC):
	@abstractmethod
	def load_ohlcv(self, symbols: list[str], date_start: datetime, date_end: datetime, interval: str) -> pl.DataFrame:
		pass
