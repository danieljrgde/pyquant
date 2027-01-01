"""Figures that show the results of the example strategies."""

import random

import matplotlib.pyplot as plt
import news_trading as news_example
import numpy as np
import pandas as pd
from breakout import Breakout
from matplotlib.ticker import PercentFormatter
from momentum_rotation import MomentumRotation
from pairs_trading import PairsTrading, make_related_prices
from price_stream import make_stream
from sample_data import make_prices
from sma_crossover import SmaCrossover
from style import BLUE, MUTED, ORANGE, RED, draw_equity, draw_fills

from pyquant import (
	Backtest,
	Bar,
	Broker,
	FixedSlippage,
	FixedSpread,
	PercentageCommission,
	Stock,
	Strategy,
	Timer,
)


class AboveAverage(Strategy):
	"""The strategy of the first tutorial."""

	def on_bar(self, bar: Bar) -> None:
		closes = [recent.close for recent in self.recent_bars(bar.symbol, 50)]
		if len(closes) < 50:
			return
		average = sum(closes) / 50
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.98 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)


class ShortTerm(Strategy):
	"""Holds the stock while its price is above its 5-day average, so it trades often."""

	def on_bar(self, bar: Bar) -> None:
		closes = [recent.close for recent in self.recent_bars(bar.symbol, 5)]
		average = sum(closes) / len(closes)
		held = self.portfolio.quantity_held(bar.symbol)
		if bar.close > average and not held:
			self.buy(bar.instrument, self.portfolio.cash * 0.97 // bar.close)
		elif bar.close < average and held:
			self.sell(bar.instrument, held)


class CoinFlip(Strategy):
	"""Trades at random."""

	def __init__(self, seed: int) -> None:
		self.coin = random.Random(seed)

	def on_bar(self, bar: Bar) -> None:
		if self.broker.open_orders() or self.coin.random() > 0.05:
			return
		held = self.portfolio.quantity_held(bar.symbol)
		if held:
			self.sell(bar.instrument, held)
		else:
			self.buy(bar.instrument, self.portfolio.cash * 0.95 // bar.close)


def first_backtest() -> None:
	prices = make_prices()
	stream = make_stream(AAPL=prices)
	results = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream)

	_, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True, height_ratios=[3, 2])
	top.plot(prices.index, prices["close"], color=MUTED, linewidth=1.1, label="Price")
	average = prices["close"].rolling(50).mean()
	top.plot(prices.index, average, color=ORANGE, label="50-day average")
	draw_fills(top, results)
	top.set_title("The price, and when the strategy traded")
	top.legend(ncols=4, loc="upper left")
	top.margins(y=0.15)

	draw_equity(bottom, results)
	holding = prices["close"] / prices["close"].iloc[0] - 1
	bottom.plot(holding.index, holding, color=ORANGE, label="Buying and holding")
	bottom.set_title("Growth since the start")
	bottom.legend(ncols=2, loc="upper left")
	bottom.margins(y=0.2)


def sma_crossover() -> None:
	prices = make_prices()
	stream = make_stream(DEMO=prices)
	results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
	_, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, height_ratios=[3, 2])
	close = prices["close"]
	top.plot(close.index, close, color=MUTED, linewidth=0.9, label="Price")
	top.plot(close.index, close.rolling(20).mean(), color=BLUE, label="20-day average")
	top.plot(close.index, close.rolling(50).mean(), color=ORANGE, label="50-day average")
	draw_fills(top, results)
	top.set_title("Bought when blue crosses above orange, sold when it crosses below")
	top.legend(ncols=5, loc="upper left", fontsize=9)
	top.margins(y=0.15)
	draw_equity(bottom, results)
	bottom.set_title("Growth since the start")


def breakout() -> None:
	prices = make_prices(3)
	stream = make_stream(DEMO=prices)
	results = Backtest(Breakout(), Broker(cash=100_000)).run(stream)
	_, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, height_ratios=[3, 2])
	top.plot(prices.index, prices["close"], color=MUTED, linewidth=1.1, label="Price")
	draw_fills(top, results)
	top.set_title("Each trade ends 10% higher or 5% lower")
	top.legend(ncols=3, loc="upper left")
	draw_equity(bottom, results)
	bottom.set_title("Growth since the start")


def momentum_rotation() -> None:
	prices = {f"STOCK{seed}": make_prices(seed) for seed in range(1, 7)}
	days = pd.DatetimeIndex(prices["STOCK1"].index)
	month_ends = days[days.month != (days + pd.offsets.BDay()).month]

	stream = make_stream(**prices)
	stream.add(Timer(timestamp=day) for day in month_ends)
	results = Backtest(MomentumRotation([*prices]), Broker(cash=100_000)).run(stream)

	_, ax = plt.subplots(figsize=(9, 3.6))
	growth = [table["close"] for table in prices.values()]
	average = sum(close / close.iloc[0] for close in growth) / len(growth) - 1
	draw_equity(ax, results)
	ax.plot(days, average, color=ORANGE, label="Holding all six")
	ax.set_title("Growth since the start")
	ax.legend(ncols=2, loc="upper left")
	ax.margins(y=0.2)


def pairs_trading() -> None:
	prices = make_prices(2)
	related = make_related_prices(prices)
	stream = make_stream(FIRST=prices, SECOND=related)
	stream.add(Timer(timestamp=day) for day in prices.index)
	broker = Broker(cash=100_000, short_selling=True, leverage=2)
	results = Backtest(PairsTrading("FIRST", "SECOND"), broker).run(stream)

	_, (top, bottom) = plt.subplots(2, 1, figsize=(9, 5.6), sharex=True)
	top.plot(prices.index, prices["close"], color=MUTED, label="FIRST")
	top.plot(prices.index, related["close"], color=ORANGE, linewidth=1, label="SECOND")
	top.set_title("The two stocks fall and rise together")
	top.legend(ncols=2, loc="upper right")
	draw_equity(bottom, results)
	bottom.set_title("Growth of the strategy")


def drawdown() -> None:
	stream = make_stream(AAPL=make_prices())
	equity = Backtest(AboveAverage(), Broker(cash=10_000)).run(stream).equity_curve
	peak = equity.cummax()
	_, ax = plt.subplots(figsize=(9, 3.6))
	ax.plot(equity.index, equity, color=BLUE, label="Equity")
	ax.plot(peak.index, peak, color=MUTED, linewidth=1, linestyle="--", label="Highest so far")
	ax.fill_between(equity.index, equity, peak, color=RED, alpha=0.18, linewidth=0)
	worst = (equity / peak - 1).idxmin()
	ax.annotate(
		f"Max drawdown: {equity[worst] / peak[worst] - 1:.0%}",
		(worst, equity[worst]),
		xytext=(0, -26),
		textcoords="offset points",
		ha="right",
	)
	ax.set_title("Drawdown is the distance below the highest point so far")
	ax.legend(ncols=2, loc="upper left")
	ax.margins(y=0.25)


def cost_drag() -> None:
	stream = make_stream(AAPL=make_prices())
	_, ax = plt.subplots(figsize=(9, 3.8))
	cases = (
		(0, "No costs", 1.0),
		(1, "Usual costs", 0.7),
		(2, "Twice", 0.45),
		(4, "4 times", 0.25),
	)
	for times, name, alpha in cases:
		broker = Broker(
			cash=10_000,
			commission=PercentageCommission(0.001 * times),
			spread=FixedSpread(0.0005 * times),
			slippage=FixedSlippage(0.001 * times),
		)
		equity = Backtest(ShortTerm(), broker).run(stream).daily_equity
		growth = equity / equity.iloc[0] - 1
		ax.plot(growth.index, growth, color=BLUE, alpha=alpha)
		ax.annotate(
			f"{name}: {growth.iloc[-1]:+.0%}",
			(growth.index[-1], growth.iloc[-1]),
			xytext=(8, 0),
			textcoords="offset points",
			va="center",
			annotation_clip=False,
		)
	ax.axhline(0, color=MUTED, linewidth=0.8)
	ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
	ax.set_title("The same strategy with more and more costs")


def lucky_coins() -> None:
	bars = [bar for bar in make_stream(AAPL=make_prices()) if isinstance(bar, Bar)]
	past, future = bars[:500], bars[500:]

	def test(seed: int, period: list[Bar]) -> float:
		return Backtest(CoinFlip(seed), Broker(cash=10_000)).run(period).total_return

	returns = [test(seed, past) for seed in range(100)]
	best = max(range(100), key=returns.__getitem__)
	later = test(best, future)

	_, ax = plt.subplots(figsize=(9, 3.6))
	counts, edges = np.histogram(returns, bins=25)
	ax.stairs(counts, edges, fill=True, color="#d9d9d9")
	top = counts.max()
	for value, color, height, text, side in (
		(returns[best], ORANGE, 0.85, f"The best coin: {returns[best]:+.0%}", "right"),
		(later, BLUE, 1.12, f"The same coin afterwards: {later:+.0%}", "left"),
	):
		ax.axvline(value, color=color, linestyle="--")
		ax.annotate(
			text,
			(value, top * height),
			xytext=(6 if side == "left" else -6, 0),
			textcoords="offset points",
			ha=side,
			va="center",
		)
	ax.set_ylim(0, top * 1.25)
	ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
	ax.set_xlabel("Return in the past")
	ax.set_ylabel("Number of coins")
	ax.set_title("100 strategies that throw a coin")


def news_trading() -> None:
	prices, news = news_example.make_prices_and_news()
	today = pd.Timestamp("2023-07-01")
	model = news_example.train(prices[prices.index < today], news[news.index < today])
	later = prices[prices.index >= today]
	stream = make_stream(DEMO=later)
	stream.add(
		news_example.News(timestamp=time, symbol="DEMO", headline=headline)
		for time, headline in news[news.index >= today].items()
	)
	strategy = news_example.NewsTrading(Stock(symbol="DEMO"), model)
	results = Backtest(strategy, Broker(cash=100_000)).run(stream)

	_, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, height_ratios=[3, 2])
	top.plot(later.index, later["close"], color=MUTED, linewidth=1.1, label="Price")
	draw_fills(top, results)
	top.set_title("It's only invested for a few days after good news")
	top.legend(ncols=3, loc="upper right")
	draw_equity(bottom, results)
	bottom.set_title("Growth since the start")
