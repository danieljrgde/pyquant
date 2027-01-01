"""Made-up daily prices, so that the examples run without any data of your own."""

import numpy as np
import pandas as pd


def make_prices(seed: int = 4, *, days: int = 750, start: float = 100.0) -> pd.DataFrame:
	"""Make up one row per business day. The same seed always gives the same prices.

	Replace this with your own table, such as
	`pd.read_csv("aapl.csv", index_col="date", parse_dates=True)`.
	"""
	rng = np.random.default_rng(seed)
	drift = 0.0004 + 0.002 * np.sin(np.arange(days) / 60)  # good and bad months
	close = start * np.exp(np.cumsum(rng.normal(drift, 0.014)))
	open_ = np.concatenate([[start], close[:-1]]) * np.exp(rng.normal(0, 0.003, days))
	return pd.DataFrame(
		{
			"open": open_,
			"high": np.maximum(open_, close) * (1 + rng.uniform(0, 0.008, days)),
			"low": np.minimum(open_, close) * (1 - rng.uniform(0, 0.008, days)),
			"close": close,
			"volume": rng.integers(500_000, 5_000_000, days),
		},
		index=pd.bdate_range("2022-01-03", periods=days, name="date"),
	).round(2)
