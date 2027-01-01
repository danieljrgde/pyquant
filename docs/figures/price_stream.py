from collections.abc import Iterable
from typing import Any

import pandas as pd

from pyquant import Bar, EventStream, Stock


def make_stream(**tables: pd.DataFrame) -> EventStream:
	"""Turn price tables into bars. Each name is the symbol of its stock."""
	stream = EventStream()
	for symbol, table in tables.items():
		rows: Iterable[Any] = table.itertuples()  # named after the columns
		for row in rows:
			stream.add(
				Bar(
					instrument=Stock(symbol=symbol),
					timestamp=row.Index,
					open=row.open,
					high=row.high,
					low=row.low,
					close=row.close,
					volume=row.volume,
				)
			)
	return stream
