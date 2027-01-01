"""Figures about events: what they are, how bars sum up prices, and what an order can fill on."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter
from matplotlib.ticker import PercentFormatter
from sample_data import make_prices
from style import BLUE, GREEN, MUTED, ORANGE, RED

MINUTES = pd.date_range("2024-01-02 09:30", "2024-01-02 16:00", freq="min")


def _make_day(seed: int = 283) -> np.ndarray:
	"""Made-up prices for each minute of a trading day, starting at 100."""
	steps = np.random.default_rng(seed).normal(0.004, 0.09, len(MINUTES) - 1)
	return 100 + np.concatenate([[0.0], np.cumsum(steps)])


def _draw_bar(ax: Axes, x: float, prices: np.ndarray, width: float = 0.25) -> None:
	ax.plot([x, x], [prices.min(), prices.max()], color=MUTED, linewidth=2.4)
	ax.plot([x - width, x], [prices[0], prices[0]], color=MUTED, linewidth=2.4)
	ax.plot([x, x + width], [prices[-1], prices[-1]], color=MUTED, linewidth=2.4)


def three_days() -> None:
	"""A few days of a stock, as a list of events."""
	events = [
		(0.0, "Bar", "close 101.20", BLUE),
		(0.9, "Dividend", "0.25 per share", GREEN),
		(1.15, "Bar", "close 102.90", BLUE),
		(1.75, "News", '"Record sales"', ORANGE),
		(2.3, "Bar", "close 106.10", BLUE),
		(2.75, "Timer", "end of the month", MUTED),
	]
	_, ax = plt.subplots(figsize=(9, 2.9))
	ax.annotate("", (3.1, 0), (-0.3, 0), arrowprops={"arrowstyle": "->", "color": MUTED})
	ax.text(3.1, -0.12, "time", ha="right", va="top", color=MUTED)
	for i, (x, name, detail, color) in enumerate(events):
		height = 0.45 if i % 2 == 0 else 1.15
		ax.plot([x, x], [0, height], color=color, linewidth=1)
		ax.scatter([x], [0], color=color, s=70, zorder=3)
		ax.text(x, height + 0.28, name, ha="center", fontweight="bold")
		ax.text(x, height + 0.06, detail, ha="center", color=MUTED, fontsize=9)
	ax.set(xlim=(-0.4, 3.15), ylim=(-0.4, 1.8))
	ax.axis("off")


def price_to_bar() -> None:
	"""All prices of a day, and the bar that sums them up."""
	prices = _make_day()
	_, (left, right) = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True, width_ratios=[3, 1.2])
	left.plot(MINUTES, prices, color=BLUE, linewidth=1.2)
	left.xaxis.set_major_formatter(DateFormatter("%H:%M"))
	left.set_title("Every price of the day")
	points = {
		"open": 0,
		"high": int(prices.argmax()),
		"low": int(prices.argmin()),
		"close": len(prices) - 1,
	}
	left.scatter(
		MINUTES[list(points.values())], prices[list(points.values())], color=ORANGE, zorder=3
	)
	_draw_bar(right, 0, prices)
	for name, minute in points.items():
		side = -1 if name == "open" else 1
		shift = 0.06 if name in {"high", "low"} else 0.32
		right.text(
			side * shift,
			prices[minute],
			f"{name} {prices[minute]:.2f}",
			ha="right" if side < 0 else "left",
			va="center",
		)
	right.set_xlim(-1.3, 1.3)
	right.set_xticks([])
	right.set_title("The bar")


def running_bar() -> None:
	"""An order placed at 14:00 can't use the earlier prices of the bar."""
	prices = _make_day()
	ordered = int(MINUTES.get_loc(pd.Timestamp("2024-01-02 14:00")))
	_, ax = plt.subplots(figsize=(9, 3.8))
	ax.axvspan(MINUTES[0], MINUTES[ordered], color=RED, alpha=0.07, linewidth=0)
	ax.plot(MINUTES[: ordered + 1], prices[: ordered + 1], color=MUTED, linewidth=1.2)
	ax.plot(MINUTES[ordered:], prices[ordered:], color=BLUE, linewidth=1.2)
	top = prices.max() + 0.5
	ax.text(MINUTES[8], top, "Before the order: can't be used", va="top")
	ax.text(MINUTES[ordered + 8], top, "After it", va="top")
	ax.axvline(MINUTES[ordered], color=ORANGE, linestyle="--")
	ax.text(
		MINUTES[ordered - 5],
		prices.min() - 0.2,
		"order placed",
		ha="right",
		color=MUTED,
		va="center",
	)
	ax.scatter([MINUTES[0]], [prices[0]], color=RED, marker="x", s=60, zorder=3)
	ax.annotate(
		"open", (MINUTES[0], prices[0]), xytext=(8, -12), textcoords="offset points", color=MUTED
	)
	ax.scatter([MINUTES[-1]], [prices[-1]], color=GREEN, edgecolor="white", s=110, zorder=3)
	ax.annotate(
		"close: fills here",
		(MINUTES[-1], prices[-1]),
		xytext=(-4, -62),
		textcoords="offset points",
		ha="right",
		arrowprops={"arrowstyle": "-", "color": MUTED, "shrinkB": 6},
	)
	ax.set_ylim(prices.min() - 0.45, top + 0.15)
	ax.xaxis.set_major_formatter(DateFormatter("%H:%M"))
	ax.set_title("A bar from 9:30 to 16:00, and an order from 14:00")


def one_day_late() -> None:
	"""The same rule on the same prices, with and without knowledge of the future."""
	prices = make_prices()
	returns = prices["close"].pct_change()
	rises = prices["close"] > prices["open"]
	_, ax = plt.subplots(figsize=(9, 3.6))
	for signal, color, name in (
		(rises, RED, "Uses the day's close before the day is over"),
		(rises.shift(1, fill_value=False), BLUE, "Trades on the next day"),
	):
		growth = (1 + returns[signal]).reindex(prices.index, fill_value=1).cumprod()
		ax.plot(growth.index, growth, color=color, label=name)
	ax.set_yscale("log")
	ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
	ax.yaxis.set_minor_formatter("")
	ax.set_title("What 100% becomes, without costs")
	ax.legend(loc="upper left")
