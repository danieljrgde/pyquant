from datetime import datetime
from typing import List

import polars as pl
import yfinance as yf

from pyquant.data.data_provider import DataProvider


class YFinanceProvider(DataProvider):
    def load_ohlcv(
        self,
        symbols: List[str],
        date_start: datetime,
        date_end: datetime,
        interval: str,
    ) -> pl.DataFrame:
        dfs = []
        for symbol in symbols:
            ticker = yf.Ticker(symbol)
            df = ticker.history(
                interval=interval, start=date_start, end=date_end
            ).reset_index()
            df = pl.from_pandas(df)
            df = df.rename(
                lambda x: f"{symbol}_" + "_".join(x.lower().split(" "))
            ).rename({f"{symbol}_date": "date"})
            dfs.append(df)
        return pl.concat(dfs, how="align")
