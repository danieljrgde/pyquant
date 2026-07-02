def max_drawdown(eq):
	"""Largest peak-to-trough decline as a fraction of the peak. Always <= 0."""
	return ((eq - eq.cummax()) / eq.cummax()).min()


def calmar(eq, p=252):
	"""CAGR divided by absolute maximum drawdown."""
	from pyquant.utils.metrics.returns import cagr

	mdd = abs(max_drawdown(eq))
	return cagr(eq, p) / mdd if mdd else float("inf")
