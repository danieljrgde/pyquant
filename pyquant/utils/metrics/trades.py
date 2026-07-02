def win_rate(pnls):
	"""Fraction of closed trades ending with positive P&L."""
	return sum(p > 0 for p in pnls) / len(pnls) if pnls else 0.0


def profit_factor(pnls):
	"""Gross profit divided by gross loss across all closed trades."""
	gp = sum(p for p in pnls if p > 0)
	gl = abs(sum(p for p in pnls if p < 0))
	return gp / gl if gl else float("inf")


def expectancy(pnls):
	"""Average P&L per closed trade."""
	return sum(pnls) / len(pnls) if pnls else 0.0
