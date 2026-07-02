import numpy as np


def total_return(eq):
	"""Total gain or loss from first to last equity point, as a fraction."""
	return eq.iloc[-1] / eq.iloc[0] - 1


def cagr(eq, p=252):
	"""Annualised growth rate equivalent to the observed total return."""
	return (eq.iloc[-1] / eq.iloc[0]) ** (p / len(eq)) - 1


def volatility(r, p=252):
	"""Annualized standard deviation of periodic returns."""
	return r.std() * np.sqrt(p)


def sharpe(r, rf=0.0, p=252):
	"""Annualized excess return per unit of total volatility."""
	ex = r - rf / p
	return np.sqrt(p) * ex.mean() / ex.std() if ex.std() else 0.0


def sortino(r, rf=0.0, p=252):
	"""Annualized excess return per unit of downside volatility."""
	ex = r - rf / p
	dn = ex[ex < 0].std()
	return np.sqrt(p) * ex.mean() / dn if dn else 0.0
