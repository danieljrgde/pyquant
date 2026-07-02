import numpy as np
import pandas as pd


def active_return(r: pd.Series, benchmark_r: pd.Series) -> pd.Series:
	"""Per-period excess return of strategy over benchmark."""
	r, b = r.align(benchmark_r, join="inner")
	return r - b


def beta(r: pd.Series, benchmark_r: pd.Series) -> float:
	"""Systematic risk of the strategy relative to the benchmark."""
	r, b = r.align(benchmark_r, join="inner")
	var = b.var()
	return r.cov(b) / var if var else 0.0


def alpha(
	r: pd.Series,
	benchmark_r: pd.Series,
	rf: float = 0.0,
	p: int = 252,
) -> float:
	"""Annualized Jensen's alpha: excess return above CAPM prediction."""
	b = beta(r, benchmark_r)
	r, br = r.align(benchmark_r, join="inner")
	excess_r = r.mean() * p - rf
	excess_b = br.mean() * p - rf
	return excess_r - b * excess_b


def tracking_error(
	r: pd.Series, benchmark_r: pd.Series, p: int = 252
) -> float:
	"""Annualized volatility of active returns."""
	return active_return(r, benchmark_r).std() * np.sqrt(p)


def information_ratio(
	r: pd.Series, benchmark_r: pd.Series, p: int = 252
) -> float:
	"""Annualized active return per unit of tracking error."""
	ar = active_return(r, benchmark_r)
	std = ar.std()
	return ar.mean() * np.sqrt(p) / std if std else 0.0


def correlation(r: pd.Series, benchmark_r: pd.Series) -> float:
	"""Pearson correlation between strategy and benchmark returns."""
	r, b = r.align(benchmark_r, join="inner")
	return r.corr(b)
