import pandas as pd
import pytest
from pandas import Timestamp

from pyquant.backtest import Backtest
from pyquant.events import Dividend, Event, FXRate, Session, SessionChange, Split
from pyquant.market.instrument import Currency
from pyquant.market.order_book import BookLevel, BookUpdate, OrderBook
from pyquant.market.prices import Bar, Quote, Trade
from pyquant.orders import OrderSide
from pyquant.strategy import Strategy

T1 = Timestamp("2024-01-02")


@pytest.fixture
def strategy(broker) -> Strategy:
	strategy = Strategy()
	strategy.connect(broker)
	return strategy


def test_options_end_up_on_the_order(strategy, aapl) -> None:
	order = strategy.buy(aapl, 5.0, limit_price=90.0, take_profit=110.0)

	assert (order.limit_price, order.take_profit) == (90.0, 110.0)
	assert strategy.broker.open_orders() == [order]


def test_buy_and_sell_choose_the_side(strategy, aapl) -> None:
	assert strategy.buy(aapl, 1.0).side == OrderSide.BUY
	assert strategy.sell(aapl, 1.0).side == OrderSide.SELL


def test_trading_before_the_run_is_refused(aapl) -> None:
	with pytest.raises(RuntimeError, match="no broker yet"):
		Strategy().buy(aapl, 1.0)


@pytest.mark.parametrize("name", ["on_bars", "on_nwes", "on_book_update"])
def test_method_that_would_never_run_is_refused(broker, make_bar, name: str) -> None:
	strategy = type("Misspelled", (Strategy,), {name: lambda self, event: None})()

	with pytest.raises(TypeError, match=f"never run: {name}"):
		Backtest(strategy, broker).run([make_bar(T1)])


def test_events_arrive_in_the_method_named_after_them(broker, make_bar) -> None:
	seen: list[tuple[str, Event]] = []

	class Recorder(Strategy):
		def on_headline(self, event: Event) -> None:
			seen.append(("headline", event))

		def on_fx_rate(self, event: FXRate) -> None:
			seen.append(("fx_rate", event))

		def on_event(self, event: Event) -> None:
			seen.append(("event", event))

	class Headline(Event):  # after the strategy, which has to work too
		pass

	class UrgentHeadline(Headline):
		pass

	headline = Headline(timestamp=T1)
	urgent = UrgentHeadline(timestamp=T1)
	rate = FXRate(timestamp=T1, base=Currency.EUR, quote=Currency.USD, rate=1.1)
	dividend = Dividend(timestamp=T1, symbol="AAPL", amount_per_share=1.0)

	Backtest(Recorder(), broker).run([headline, urgent, rate, dividend, make_bar(T1)])

	assert seen == [
		("headline", headline),
		("headline", urgent),  # through what it inherits from
		("fx_rate", rate),
		("event", dividend),  # has no method here
	]


def test_each_event_reaches_the_method_meant_for_it(broker, aapl, make_bar, make_book) -> None:
	seen: list[tuple[str, object]] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			seen.append(("bar", bar))

		def on_trade(self, trade: Trade) -> None:
			seen.append(("trade", trade))

		def on_quote(self, quote: Quote) -> None:
			seen.append(("quote", quote))

		def on_book(self, book: OrderBook) -> None:
			seen.append(("book", book.best_ask))

		def on_event(self, event: Event) -> None:
			seen.append(("event", event))

	bar = make_bar(T1)
	trade = Trade(instrument=aapl, timestamp=T1, price=100.0, size=1.0)
	quote = Quote(instrument=aapl, timestamp=T1, bid=1.0, bid_size=1.0, ask=2.0, ask_size=1.0)
	update = BookUpdate(instrument=aapl, timestamp=T1, asks=[BookLevel(99.5, 2.0)])
	dividend = Dividend(timestamp=T1, symbol="AAPL", amount_per_share=1.0)

	# The dividend comes first, because it applies before the prices of its time
	stream = [dividend, bar, trade, quote, make_book(T1, size=1.0), update]
	Backtest(Recorder(), broker).run(stream)

	assert seen == [
		("event", dividend),
		("bar", bar),
		("trade", trade),
		("quote", quote),
		("book", (100.0, 1.0)),
		("book", (99.5, 2.0)),
	]


def test_strategy_sees_the_market_with_the_current_event(broker, make_bar) -> None:
	prices: list[float] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			prices.append(self.market.prices["AAPL"])

	Backtest(Recorder(), broker).run([make_bar(T1, close=102.0)])

	assert prices == [102.0]


# --- RECENT BARS ---


def test_recent_bars_are_the_last_ones_including_the_current(broker, make_bar) -> None:
	seen: list[list[float]] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			seen.append([recent.close for recent in self.recent_bars(bar.symbol, 2)])

	closes = [100.0, 101.0, 102.0]
	Backtest(Recorder(), broker).run(
		[make_bar(T1 + pd.Timedelta(days=i), close=close) for i, close in enumerate(closes)]
	)

	assert seen == [[100.0], [100.0, 101.0], [101.0, 102.0]]


def test_recent_bars_of_an_unknown_symbol_are_empty(strategy) -> None:
	assert strategy.recent_bars("MSFT", 5) == []


def test_recent_bars_leave_out_sessions_the_strategy_does_not_trade(broker, make_bar) -> None:
	strategy = Strategy()
	early = SessionChange(timestamp=T1, symbol="AAPL", session=Session.PRE_MARKET)
	regular_time = T1 + pd.Timedelta(hours=1)
	regular = SessionChange(timestamp=regular_time, symbol="AAPL", session=Session.REGULAR)
	bars = [make_bar(T1), make_bar(regular_time)]

	Backtest(strategy, broker).run([early, bars[0], regular, bars[1]])

	assert strategy.recent_bars("AAPL", 5) == [bars[1]]


def test_split_shows_older_bars_in_new_shares(strategy, make_bar) -> None:
	strategy.dispatch(make_bar(T1, open=100.0, high=110.0, low=90.0, close=104.0, volume=50.0))
	strategy.dispatch(Split(timestamp=T1, symbol="AAPL", ratio=2.0))

	(bar,) = strategy.recent_bars("AAPL", 1)

	assert (bar.open, bar.high, bar.low, bar.close) == (50.0, 55.0, 45.0, 52.0)
	assert bar.volume == pytest.approx(100.0)


def test_new_run_starts_without_the_bars_of_the_last_one(strategy, make_broker, make_bar) -> None:
	strategy.dispatch(make_bar(T1))
	strategy.connect(make_broker())
	assert strategy.recent_bars("AAPL", 5) == []


def test_asking_for_no_bars_is_refused(strategy) -> None:
	with pytest.raises(ValueError, match="at least 1"):
		strategy.recent_bars("AAPL", 0)
