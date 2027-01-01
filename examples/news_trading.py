"""News trading: let a model read the headlines, and buy after good ones.

The model learns from old headlines which words came before rising prices. The strategy then
trades on newer ones, which the model has never seen. Run it with:

	uv run python examples/news_trading.py
"""

from collections import defaultdict
from collections.abc import Iterable
from statistics import fmean
from typing import Any

import numpy as np
import pandas as pd
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, Event, EventStream, Stock, Strategy

DAYS_TO_HOLD = 5
RELEASED_AT = pd.Timedelta(hours=18)  # after the market closes

GOOD = ["record profit this quarter", "strong demand for new product", "wins large contract"]
BAD = ["profit warning this quarter", "weak demand for new product", "loses large contract"]
NEUTRAL = ["opens new office", "names new chair", "moves the annual meeting"]


class News(Event):
	"""A headline about a company."""

	symbol: str
	headline: str


class WordModel:
	"""Expects from a headline what its words brought in the past."""

	def __init__(self, headlines: Iterable[str], returns: Iterable[float]) -> None:
		seen = defaultdict(list)
		for headline, change in zip(headlines, returns, strict=True):
			for word in headline.split():
				seen[word].append(change)
		self.effects = {word: fmean(changes) for word, changes in seen.items()}

	def predict(self, headline: str) -> float:
		"""Return the expected price change as a fraction, such as 0.02 for a rise of 2%."""
		return fmean(self.effects.get(word, 0.0) for word in headline.split())


class NewsTrading(Strategy):
	"""Buys after promising headlines, and sells a few days later."""

	def __init__(self, stock: Stock, model: WordModel, *, threshold: float = 0.01) -> None:
		self.stock = stock
		self.model = model
		self.threshold = threshold
		self.days_held = 0

	def on_news(self, news: News) -> None:
		if self.portfolio.positions or self.broker.open_orders():
			return
		if self.model.predict(news.headline) > self.threshold:
			price = self.market.prices[news.symbol]
			self.buy(self.stock, self.portfolio.cash * 0.95 // price)
			self.days_held = 0

	def on_bar(self, bar: Bar) -> None:
		held = self.portfolio.quantity_held(bar.symbol)
		if held:
			self.days_held += 1
			if self.days_held == DAYS_TO_HOLD:
				self.sell(bar.instrument, held)


def make_prices_and_news() -> tuple[pd.DataFrame, pd.Series]:
	"""Make up prices that react to headlines, and the headlines with their times."""
	prices = make_prices()
	rng = np.random.default_rng(7)
	growth = np.ones(len(prices))
	headlines = {}
	for day in range(5, len(prices) - DAYS_TO_HOLD, 8):
		effect, choices = [(0.008, GOOD), (-0.008, BAD), (0.0, NEUTRAL)][rng.integers(3)]
		headlines[prices.index[day] + RELEASED_AT] = str(rng.choice(choices))
		growth[day + 1 : day + 1 + DAYS_TO_HOLD] += effect
	factor = growth.cumprod()
	names = ("open", "high", "low", "close")
	changed = prices.assign(**{name: (prices[name] * factor).round(2) for name in names})
	return changed, pd.Series(headlines)


def train(prices: pd.DataFrame, news: pd.Series) -> WordModel:
	"""Teach the model what the price did in the days after each headline."""
	returns = prices["close"].pct_change(DAYS_TO_HOLD).shift(-DAYS_TO_HOLD).dropna()
	returns.index += RELEASED_AT
	known = news[news.index.isin(returns.index)]  # without those whose outcome is still open
	return WordModel(known, returns[known.index])


def main() -> None:
	prices, news = make_prices_and_news()
	today = pd.Timestamp("2023-07-01")
	model = train(prices[prices.index < today], news[news.index < today])

	stock = Stock(symbol="DEMO")
	stream = EventStream()
	rows: Iterable[Any] = prices[prices.index >= today].itertuples()  # named after the columns
	for row in rows:
		stream.add(
			Bar(
				instrument=stock,
				timestamp=row.Index,
				open=row.open,
				high=row.high,
				low=row.low,
				close=row.close,
				volume=row.volume,
			)
		)
	for time, headline in news[news.index >= today].items():
		stream.add(News(timestamp=time, symbol=stock.symbol, headline=headline))

	results = Backtest(NewsTrading(stock, model), Broker(cash=100_000)).run(stream)

	for name, value in results.summary().items():
		print(f"{name:<20}{value:>12,.4f}")


if __name__ == "__main__":
	main()
