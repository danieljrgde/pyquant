"""Figures that show how orders, brackets, margin and options work."""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
from style import BLUE, GREEN, MUTED, ORANGE, RED, draw_bars

from pyquant import (
	Backtest,
	Bar,
	Broker,
	FixedSlippage,
	FixedSpread,
	Future,
	OrderOptions,
	Stock,
	Strategy,
	Timestamp,
)

AAPL = Stock(symbol="AAPL")


class OneOrder(Strategy):
	"""Places a single buy order on the first bar."""

	def __init__(self, quantity: float, options: OrderOptions) -> None:
		self.quantity = quantity
		self.options = options

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, self.quantity, **self.options)


def make_day(day: int, prices: tuple[float, float, float, float], volume: float) -> Bar:
	open_, high, low, close = prices
	return Bar(
		instrument=AAPL,
		timestamp=Timestamp(2024, 1, day),
		open=open_,
		high=high,
		low=low,
		close=close,
		volume=volume,
	)


def open_free_account(cash: float = 100_000) -> Broker:
	"""An account without costs, so that fills lie exactly on the prices shown."""
	return Broker(cash, commission=[], spread=FixedSpread(0), slippage=FixedSlippage(0))


def order_types() -> None:
	days = [
		(100.0, 101.5, 99.0, 101.0),
		(100.5, 102.0, 99.5, 100.0),
		(99.5, 100.0, 96.5, 97.5),
		(98.0, 100.5, 97.5, 100.0),
		(100.5, 104.5, 100.0, 104.0),
		(104.5, 106.0, 103.5, 105.5),
	]
	bars = [make_day(2 + i, prices, 1_000_000) for i, prices in enumerate(days)]
	cases: list[tuple[str, OrderOptions, list[tuple[float, str]]]] = [
		("Market: at the next open", {}, []),
		("Limit 98: once it's this cheap", {"limit_price": 98.0}, [(98.0, "limit")]),
		("Stop 103: once it rises this far", {"stop_price": 103.0}, [(103.0, "stop")]),
	]
	_, axes = plt.subplots(1, 3, figsize=(10, 3.6), sharey=True)
	for ax, (title, options, lines) in zip(axes, cases, strict=True):
		results = Backtest(OneOrder(10, options), open_free_account()).run(bars)
		draw_bars(ax, bars)
		for price, name in lines:
			ax.axhline(price, color=ORANGE, linewidth=1.2, linestyle="--")
			ax.text(5.4, price + 0.15, name, color=MUTED, ha="right", va="bottom")
		(fill,) = results.fills
		x = fill.timestamp.day - 2
		ax.scatter([x], [fill.price], marker="^", color=GREEN, edgecolor="white", s=130, zorder=3)
		ax.set_xlabel(f"bought on day {x + 1} at {fill.price:g}")
		ax.axvline(0, color=BLUE, linewidth=7, alpha=0.15)
		ax.set_title(title)
		ax.set_xticks(range(len(bars)), [f"day {i + 1}" for i in range(len(bars))], fontsize=8)


class BuyWithStop(Strategy):
	"""Buys on the first bar, and protects the shares with a stop."""

	def __init__(self, options: OrderOptions) -> None:
		self.options = options

	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 10)
			self.sell(bar.instrument, 10, **self.options)


def price_gap() -> None:
	days = [
		(100.0, 101.0, 98.5, 99.5),
		(99.5, 100.0, 97.5, 98.0),
		(90.0, 92.0, 88.5, 91.0),
		(91.0, 92.5, 89.5, 90.5),
	]
	bars = [make_day(2 + i, prices, 1_000_000) for i, prices in enumerate(days)]
	strategy = BuyWithStop({"stop_price": 95.0})
	fill = Backtest(strategy, open_free_account()).run(bars).fills[-1]
	sold = fill.timestamp.day - 2

	_, ax = plt.subplots(figsize=(8, 3.6))
	draw_bars(ax, bars)
	ax.axhline(95, color=ORANGE, linestyle="--", linewidth=1.2)
	ax.text(-0.3, 95.25, "stop at 95", color=MUTED)
	ax.axhspan(92, 97.5, xmin=0.02, xmax=0.98, color=RED, alpha=0.07, linewidth=0)
	ax.text(3.3, 96.6, "nobody traded at these prices", color=MUTED, ha="right")
	ax.scatter(
		[sold - 0.22], [fill.price], marker="v", color=RED, edgecolor="white", s=130, zorder=3
	)
	ax.annotate(
		f"sold at {fill.price:g}",
		(sold - 0.22, fill.price),
		xytext=(-12, 0),
		textcoords="offset points",
		ha="right",
		va="center",
	)
	ax.set_xticks(range(len(bars)), [f"day {i + 1}" for i in range(len(bars))])
	ax.set_xlim(-0.5, 3.5)
	ax.set_title("The price jumps over the stop")


def trailing_stop() -> None:
	closes = [100, 102, 101, 104, 107, 106, 110, 113, 111, 115, 112, 108, 103, 104]
	bars = []
	previous = 100.0
	for i, close in enumerate(closes):
		high, low = max(previous, close) + 0.6, min(previous, close) - 0.6
		bars.append(make_day(2 + i, (previous, high, low, close), 1_000_000))
		previous = close
	strategy = BuyWithStop({"trail_pct": 0.08})
	_, fill = Backtest(strategy, open_free_account()).run(bars).fills
	sold = fill.timestamp.day - 2
	highest = np.maximum.accumulate([bar.high for bar in bars[:sold]])
	stop = [*(highest * 0.92), highest[-1] * 0.92]

	_, ax = plt.subplots(figsize=(8, 3.8))
	draw_bars(ax, bars)
	ax.step(range(sold + 1), stop, where="post", color=ORANGE, label="Stop, 8% below the highest")
	ax.scatter([sold], [fill.price], marker="v", color=RED, edgecolor="white", s=130, zorder=3)
	ax.annotate(
		f"sold at {fill.price:.1f}",
		(sold, fill.price),
		xytext=(-10, -14),
		textcoords="offset points",
		ha="right",
	)
	ax.set_xticks(range(len(bars)), [f"day {i + 1}" for i in range(len(bars))], fontsize=8)
	ax.set_title("The stop follows the price up, but never down")
	ax.legend(loc="upper left")


def volume_limit() -> None:
	volumes = [90_000, 60_000, 120_000, 70_000, 100_000]
	closes = [100.0, 100.8, 101.9, 102.4, 103.0]
	bars = [
		make_day(2 + i, (price, price + 0.8, price - 0.8, price), volume)
		for i, (price, volume) in enumerate(zip(closes, volumes, strict=True))
	]
	results = Backtest(OneOrder(20_000, {}), open_free_account(5_000_000)).run(bars)
	taken = {fill.timestamp: fill.quantity for fill in results.fills}
	mine = np.array([taken.get(bar.timestamp, 0.0) for bar in bars])

	_, ax = plt.subplots(figsize=(8, 3.6))
	names = [f"day {i + 1}" for i in range(len(bars))]
	ax.bar(names, volumes, width=0.5, color="#d9d9d9", label="Volume of the day")
	ax.bar(names, mine, width=0.5, color=BLUE, label="What your order got")
	for x, (quantity, bar) in enumerate(zip(mine, bars, strict=True)):
		if quantity:
			ax.text(x, quantity + 2_500, f"{quantity:,.0f} at {bar.open:g}", ha="center")
	ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
	ax.set_title("An order for 20,000 shares, placed on day 1")
	ax.legend(ncols=2, loc="upper left")
	ax.set_ylim(0, 150_000)


def bracket() -> None:
	closes = [100, 101, 99.5, 102, 104, 103, 106, 108.5, 111, 109]
	bars = []
	previous = 100.0
	for i, close in enumerate(closes):
		high, low = max(previous, close) + 0.8, min(previous, close) - 0.8
		bars.append(make_day(2 + i, (previous, high, low, close), 1_000_000))
		previous = close
	options: OrderOptions = {"take_profit": 110.0, "stop_loss": 95.0}
	entry, leave = Backtest(OneOrder(10, options), open_free_account()).run(bars).fills
	start, end = entry.timestamp.day - 2, leave.timestamp.day - 2

	_, ax = plt.subplots(figsize=(8, 3.8))
	draw_bars(ax, bars)
	ax.plot([start, end], [110, 110], color=GREEN, linestyle="--")
	ax.plot([start, end], [95, 95], color=RED, linestyle="--")
	ax.text(start, 110.4, "take_profit=110")
	ax.text(start, 93.6, "stop_loss=95")
	for fill, x, marker, color, text, shift in (
		(entry, start, "^", GREEN, "bought", (10, -14)),
		(leave, end, "v", RED, "sold, and the stop-loss is cancelled", (-8, 12)),
	):
		ax.scatter(
			[x], [fill.price], marker=marker, color=color, edgecolor="white", s=130, zorder=3
		)
		ha = "left" if shift[0] > 0 else "right"
		ax.annotate(text, (x, fill.price), xytext=shift, textcoords="offset points", ha=ha)
	ax.set_ylim(92, 114)
	ax.set_xticks(range(len(bars)), [f"day {i + 1}" for i in range(len(bars))])
	ax.set_title("A bracket decides on both exits when you buy")


def margin_call() -> None:
	future = Future(
		symbol="GC", contract_size=100, initial_margin=12_000, maintenance_margin=11_000
	)
	prices = [2_000, 2_010, 1_995, 1_985, 1_970, 1_955, 1_935, 1_930]
	bars = [
		make_day(2 + i, (price, price, price, price), 1_000_000).model_copy(
			update={"instrument": future}
		)
		for i, price in enumerate(prices)
	]
	results = Backtest(OneOrder(1, {}), open_free_account(16_500)).run(bars)

	_, ax = plt.subplots(figsize=(8, 3.6))
	equity = results.equity_curve
	ax.plot(range(len(equity)), equity, color=BLUE, marker="o", label="Your equity")
	ax.axhline(11_000, color=ORANGE, linestyle="--", label="Needed to keep the contract")
	call = int(np.argmax(equity.to_numpy() < 11_000))
	ax.annotate(
		"margin call",
		(call, equity.iloc[call]),
		xytext=(-62, -4),
		textcoords="offset points",
		va="center",
	)
	ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
	ax.set_xticks(range(len(bars)), [f"day {i + 1}" for i in range(len(bars))])
	ax.set_title("The broker closes the position when your equity gets too low")
	ax.legend(loc="upper right")
	ax.margins(y=0.2)


def option_payoff() -> None:
	at_expiry = np.linspace(70, 130, 200)
	_, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
	for ax, name, worth in (
		(axes[0], "Call: the right to buy at 100", np.maximum(at_expiry - 100, 0)),
		(axes[1], "Put: the right to sell at 100", np.maximum(100 - at_expiry, 0)),
	):
		ax.plot(at_expiry, worth - 5, color=BLUE, linewidth=2.2)
		ax.axhline(0, color=MUTED, linewidth=0.8)
		ax.axvline(100, color=ORANGE, linewidth=1.2, linestyle="--")
		ax.text(100.8, 21, "strike", color=MUTED)
		ax.set_title(name)
		ax.set_xlabel("Price of the underlying at expiry")
	axes[0].set_ylabel("Profit per share, after paying 5")
