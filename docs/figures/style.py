"""One look for all figures of the documentation, and the pieces that several of them use."""

import logging
from collections.abc import Sequence

from matplotlib.axes import Axes
from matplotlib.ticker import PercentFormatter

from pyquant import BacktestResults, Bar, OrderSide

MUTED = "#666666"
BLUE = "#257de0"  # the strategy
ORANGE = "#f47230"  # what it's compared with
GREEN = "#008a17"  # a gain, always with a label or marker shape
RED = "#ec4647"  # a loss, the same

logging.getLogger("pyquant").setLevel(logging.ERROR)  # one figure shows a margin call on purpose


def draw_bars(ax: Axes, bars: Sequence[Bar]) -> None:
	"""Draw each bar as a line from low to high, with ticks for open (left) and close (right)."""
	for x, bar in enumerate(bars):
		ax.plot([x, x], [bar.low, bar.high], color=MUTED, linewidth=1.8)
		ax.plot([x - 0.22, x], [bar.open, bar.open], color=MUTED, linewidth=1.8)
		ax.plot([x, x + 0.22], [bar.close, bar.close], color=MUTED, linewidth=1.8)


def draw_fills(ax: Axes, results: BacktestResults) -> None:
	"""Mark where a strategy bought (triangle up) and sold (triangle down)."""
	for side, marker, color, name in (
		(OrderSide.BUY, "^", GREEN, "Bought"),
		(OrderSide.SELL, "v", RED, "Sold"),
	):
		fills = [fill for fill in results.fills if fill.side == side]
		ax.scatter(
			[fill.timestamp for fill in fills],
			[fill.price for fill in fills],
			marker=marker,
			color=color,
			edgecolor="white",
			s=70,
			zorder=3,
			label=name,
		)


def draw_equity(ax: Axes, results: BacktestResults) -> None:
	"""Draw the equity as growth since the start."""
	growth = results.daily_equity / results.daily_equity.iloc[0] - 1
	ax.plot(growth.index, growth, color=BLUE, label="Strategy")
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
