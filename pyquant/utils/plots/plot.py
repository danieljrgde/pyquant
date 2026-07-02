import pandas as pd


def plot_equity(equity_curve: pd.Series) -> None:
	import matplotlib.pyplot as plt

	# Obtain data
	series = equity_curve

	# Create figure
	_, ax = plt.subplots(figsize=(12, 5))

	# Plot elements
	series.plot(ax=ax, color="steelblue", linewidth=1.5)
	ax.set_title("Equity Curve")
	ax.set_ylabel("Portfolio Value")
	ax.grid(True, alpha=0.3)

	# Configure and show
	plt.tight_layout()
	plt.show()


def plot_drawdown(equity_curve: pd.Series) -> None:
	import matplotlib.pyplot as plt

	# Obtain data
	drawdown = (equity_curve - equity_curve.cummax()) / equity_curve.cummax()

	# Create figure
	_, ax = plt.subplots(figsize=(12, 4))

	# Plot elements
	ax.fill_between(drawdown.index, drawdown.values, 0, color="crimson", alpha=0.6)
	drawdown.plot(ax=ax, color="crimson", linewidth=0.8)
	ax.set_title("Drawdown")
	ax.set_ylabel("Drawdown")
	ax.grid(True, alpha=0.3)

	# Configure and show
	plt.tight_layout()
	plt.show()


def plot_returns(equity_curve: pd.Series) -> None:
	import matplotlib.pyplot as plt

	# Obtain data
	returns = equity_curve.pct_change().dropna()

	# Create figure
	_, ax = plt.subplots(figsize=(8, 5))

	# Plot elements
	ax.hist(returns, bins=50, color="steelblue", edgecolor="white", linewidth=0.3)
	ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
	ax.set_title("Daily Returns Distribution")
	ax.set_xlabel("Return")
	ax.set_ylabel("Frequency")
	ax.grid(True, alpha=0.3)

	# Configure and show
	plt.tight_layout()
	plt.show()


def plot_trades(closed_pnls: list[tuple[str, float]]) -> None:
	import matplotlib.pyplot as plt

	if not closed_pnls:
		return

	# Obtain data
	pnls = [p for _, p in closed_pnls]

	# Create figure
	_, ax = plt.subplots(figsize=(8, 5))

	# Plot elements
	ax.hist(pnls, bins=50, color="steelblue", edgecolor="white", linewidth=0.3)
	ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
	ax.set_title("Trade P&L Distribution")
	ax.set_xlabel("P&L")
	ax.set_ylabel("Frequency")
	ax.grid(True, alpha=0.3)

	# Configure and show
	plt.tight_layout()
	plt.show()


def plot_dashboard(results) -> None:
	import matplotlib.pyplot as plt
	from matplotlib import gridspec

	# Obtain data
	eq = results.equity_curve
	drawdown = (eq - eq.cummax()) / eq.cummax()
	returns = eq.pct_change().dropna()

	# Create figure
	fig = plt.figure(figsize=(14, 10))
	gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.4, wspace=0.35)

	# Plot elements
	ax1 = fig.add_subplot(gs[0, :])
	eq.plot(ax=ax1, color="steelblue", linewidth=1.5)
	ax1.set_title("Equity Curve")
	ax1.set_ylabel("Portfolio Value")
	ax1.grid(True, alpha=0.3)

	ax2 = fig.add_subplot(gs[1, 0])
	ax2.fill_between(drawdown.index, drawdown.values, 0, color="crimson", alpha=0.6)
	drawdown.plot(ax=ax2, color="crimson", linewidth=0.8)
	ax2.set_title("Drawdown")
	ax2.set_ylabel("Drawdown")
	ax2.grid(True, alpha=0.3)

	ax3 = fig.add_subplot(gs[1, 1])
	ax3.hist(returns, bins=50, color="steelblue", edgecolor="white", linewidth=0.3)
	ax3.axvline(0, color="black", linewidth=0.8, linestyle="--")
	ax3.set_title("Daily Returns")
	ax3.set_xlabel("Return")
	ax3.grid(True, alpha=0.3)

	# Configure and show
	plt.show()
