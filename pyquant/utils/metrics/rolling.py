import numpy as np
import pandas as pd


def rolling_sharpe(
	r: pd.Series, window: int = 252, rf: float = 0.0
) -> pd.Series:
	"""Rolling annualized Sharpe ratio over a lookback window."""
	excess = r - rf / window
	mean = excess.rolling(window).mean()
	std = excess.rolling(window).std()
	return (mean / std) * np.sqrt(window)


def rolling_volatility(r: pd.Series, window: int = 252) -> pd.Series:
	"""Rolling annualized standard deviation of returns."""
	return r.rolling(window).std() * np.sqrt(window)


def rolling_drawdown(eq: pd.Series, window: int = 252) -> pd.Series:
	"""Rolling maximum drawdown over a lookback window."""

	def _max_dd(s: pd.Series) -> float:
		peak = s.cummax()
		return ((s - peak) / peak).min()

	return eq.rolling(window).apply(_max_dd, raw=False)


def rolling_beta(
	r: pd.Series, benchmark_r: pd.Series, window: int = 252
) -> pd.Series:
	"""Rolling beta of strategy returns relative to benchmark."""
	r, b = r.align(benchmark_r, join="inner")
	return r.rolling(window).cov(b) / b.rolling(window).var()


def rolling_information_ratio(
	r: pd.Series, benchmark_r: pd.Series, window: int = 252
) -> pd.Series:
	"""Rolling annualized information ratio over a lookback window."""
	r, b = r.align(benchmark_r, join="inner")
	ar = r - b
	return (ar.rolling(window).mean() / ar.rolling(window).std()) * np.sqrt(window)
