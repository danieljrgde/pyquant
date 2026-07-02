import math

import pandas as pd


def sharpe_tstat(r: pd.Series, rf: float = 0.0) -> float:
	"""t-statistic for the null hypothesis that expected Sharpe = 0."""
	ex = r - rf / len(r)
	n = len(ex)
	std = ex.std()
	if std == 0 or n < 2:
		return 0.0
	return ex.mean() / (std / math.sqrt(n))


def sharpe_pvalue(r: pd.Series, rf: float = 0.0) -> float:
	"""One-tailed p-value for Sharpe > 0 (requires scipy)."""
	try:
		from scipy.stats import t as t_dist
	except ImportError as e:
		raise ImportError(
			"scipy is required for p-values: pip install scipy"
		) from e
	t = sharpe_tstat(r, rf=rf)
	return float(t_dist.sf(t, df=len(r) - 1))


def returns_tstat(r: pd.Series) -> float:
	"""t-statistic for the null hypothesis that expected return = 0."""
	n = len(r)
	std = r.std()
	if std == 0 or n < 2:
		return 0.0
	return r.mean() / (std / math.sqrt(n))


def returns_pvalue(r: pd.Series) -> float:
	"""One-tailed p-value for positive expected return (requires scipy)."""
	try:
		from scipy.stats import t as t_dist
	except ImportError as e:
		raise ImportError(
			"scipy is required for p-values: pip install scipy"
		) from e
	t = returns_tstat(r)
	return float(t_dist.sf(t, df=len(r) - 1))
