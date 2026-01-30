from datetime import datetime

import polars as pl

from pyquant.order import Order
from pyquant.strategy import Strategy


class BuyAndHold(Strategy):
	def __init__(self, buy_date: datetime):
		self.buy_date = buy_date

	def generate_signals(self, symbols: list[str], df_ohlcv: pl.DataFrame) -> pl.DataFrame:
		return df_ohlcv

	def next(
		self,
		symbols: list[str],
		ohlcv: dict,
		prev_ohlcvs: pl.DataFrame,
		cash: float,
		holdings: dict[str, float],
	) -> list[Order]:
		if ohlcv["date"] == self.buy_date:
			return [Order()]
		return []
