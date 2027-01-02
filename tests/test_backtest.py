import pandas as pd
import pytest
from pandas import Timestamp

from pyquant.backtest import Backtest
from pyquant.events import Event, FXRate, Session, SessionChange, Split, Timer
from pyquant.market.instrument import Currency, Stock
from pyquant.market.prices import Bar
from pyquant.orders import Fill, OrderStatus, OrderUpdate
from pyquant.strategy import Strategy
from pyquant.stream import EventStream

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


def make_bars(
	symbol: str,
	closes: list[float],
	start: str = "2024-01-02",
) -> list[Bar]:
	instrument = Stock(symbol=symbol, currency=Currency.USD)
	dates = pd.bdate_range(start=start, periods=len(closes))
	return [
		Bar(
			instrument=instrument,
			timestamp=Timestamp(d),
			open=c,
			high=c * 1.01,
			low=c * 0.99,
			close=c,
			volume=1_000_000.0,
		)
		for d, c in zip(dates, closes, strict=False)
	]


class BuyAndHold(Strategy):
	"""Buys the full position on the first bar and holds."""

	def __init__(self, symbol: str) -> None:
		self.symbol = symbol
		self._invested = False

	def on_bar(self, bar: Bar) -> None:
		if self._invested or bar.instrument.symbol != self.symbol:
			return
		# Size at 99% of cash so the order can still be paid for at the next
		# bar's price, which may be slightly higher than the signal price.
		self.buy(bar.instrument, self.portfolio.cash * 0.99 // bar.close)
		self._invested = True


def test_equity_curve_length_matches_bars(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0 + i for i in range(20)])
	results = Backtest(Strategy(), broker).run(iter(bars))
	assert len(results.equity_curve) == 20


@pytest.mark.parametrize(
	"stream",
	[
		pytest.param([], id="no events"),
		pytest.param(
			[FXRate(timestamp=T1, base=Currency.EUR, quote=Currency.USD, rate=1.1)],
			id="no market events",
		),
	],
)
def test_stream_without_market_events_is_refused(broker, stream: list[Event]) -> None:
	with pytest.raises(ValueError, match="no market events"):
		Backtest(Strategy(), broker).run(iter(stream))


def test_events_out_of_order_are_refused(broker) -> None:
	first, second = make_bars("AAPL", closes=[100.0, 101.0])

	with pytest.raises(ValueError, match="time order"):
		Backtest(Strategy(), broker).run([second, first])


def test_broker_that_was_already_used_is_refused(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 101.0])
	Backtest(Strategy(), broker).run(bars)

	with pytest.raises(ValueError, match="already used"):
		Backtest(Strategy(), broker).run(bars)


def test_buy_and_hold_positive_return_on_uptrend(broker) -> None:
	closes = [100.0 * (1.001**i) for i in range(252)]
	bars = make_bars("AAPL", closes=closes)
	results = Backtest(BuyAndHold("AAPL"), broker).run(iter(bars))
	assert results.total_return > 0


def test_do_nothing_equity_stays_flat(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0 + i for i in range(10)])
	results = Backtest(Strategy(), broker).run(iter(bars))
	assert results.total_return == pytest.approx(0.0)


def test_buy_and_hold_one_trade(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0, 110.0])
	results = Backtest(BuyAndHold("AAPL"), broker).run(iter(bars))
	assert results.closed_trades == []  # the position was never closed


def test_results_repr_contains_key_metrics(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0, 110.0])
	results = Backtest(BuyAndHold("AAPL"), broker).run(iter(bars))
	r = repr(results)
	assert "total_return" in r
	assert "sharpe_ratio" in r
	assert "max_drawdown" in r


def test_summary_contains_expected_keys(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0])
	results = Backtest(Strategy(), broker).run(iter(bars))
	summary = results.summary()
	for key in (
		"total_return",
		"sharpe_ratio",
		"max_drawdown",
		"win_rate",
		"closed_trades",
	):
		assert key in summary


def test_elapsed_seconds_is_positive(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0])
	results = Backtest(Strategy(), broker).run(iter(bars))
	assert results.elapsed_seconds > 0


def test_benchmark_metrics_available_when_benchmark_passed(broker) -> None:
	closes = [100.0 + i for i in range(50)]
	bars = make_bars("AAPL", closes=closes)
	benchmark = pd.Series(
		closes,
		index=pd.DatetimeIndex(pd.bdate_range(start="2024-01-02", periods=50)),
	)
	results = Backtest(Strategy(), broker).run(iter(bars), benchmark=benchmark)
	# Should not raise
	_ = results.beta
	_ = results.alpha
	_ = results.information_ratio


def test_on_start_and_on_end_called(broker) -> None:
	calls: list[str] = []

	class TrackedStrategy(Strategy):
		def on_start(self) -> None:
			calls.append("start")

		def on_end(self) -> None:
			calls.append("end")

	bars = make_bars("AAPL", closes=[100.0])
	Backtest(TrackedStrategy(), broker).run(iter(bars))
	assert calls == ["start", "end"]


@pytest.mark.parametrize(
	("base", "quote", "rate"),
	[(Currency.USD, Currency.JPY, 200.0), (Currency.JPY, Currency.USD, 0.005)],
)
def test_fx_rate_is_applied_in_either_quoting_direction(make_broker, base, quote, rate) -> None:
	broker = make_broker(cash={Currency.USD: 1_000.0, Currency.JPY: 1_000_000.0})
	bar = make_bars("AAPL", closes=[100.0])[0]
	fx = FXRate(timestamp=bar.timestamp, base=base, quote=quote, rate=rate)
	results = Backtest(Strategy(), broker).run([fx, bar])
	assert results.equity_curve.iloc[-1] == pytest.approx(6_000.0)


def test_strategy_can_place_a_bracket(broker) -> None:
	class BuyWithBracket(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if self.broker.orders:
				return
			self.buy(bar.instrument, 1.0, take_profit=110.0, stop_loss=90.0)

	bars = make_bars("AAPL", closes=[100.0, 100.0, 112.0])
	results = Backtest(BuyWithBracket(), broker).run(bars)
	assert len(results.closed_trades) == 1
	assert results.realized_pnl == pytest.approx(12.0)  # gaps over the limit to the open


def test_order_cannot_fill_on_another_symbols_bar_of_the_same_time(broker) -> None:
	class BuyMsftWhenAaplTrades(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if bar.instrument.symbol == "AAPL" and not self.broker.orders:
				self.buy(Stock(symbol="MSFT"), 1.0)

	stream = EventStream()
	stream.add(make_bars("AAPL", closes=[100.0, 101.0]))
	stream.add(make_bars("MSFT", closes=[200.0, 210.0]))
	results = Backtest(BuyMsftWhenAaplTrades(), broker).run(stream)

	assert [(f.timestamp, f.price) for f in results.fills] == [(T2, 210.0)]


def test_split_applies_before_the_bar_it_shares_a_time_with(broker) -> None:
	class BuyOnce(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if not self.broker.orders:
				self.buy(bar.instrument, 10.0)

	bars = make_bars("AAPL", closes=[100.0, 100.0, 50.0])
	split = Split(timestamp=bars[2].timestamp, symbol="AAPL", ratio=2.0)

	results = Backtest(BuyOnce(), broker).run([*bars, split])

	assert results.equity_curve.tolist() == pytest.approx([10_000.0] * 3)


def test_timer_runs_after_all_bars_of_its_time(broker) -> None:
	seen: list[str] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			seen.append(bar.instrument.symbol)

		def on_timer(self, timer: Timer) -> None:
			seen.append("timer")

	stream = EventStream()
	stream.add(Timer(timestamp=T1))
	stream.add(make_bars("AAPL", closes=[1.0]))
	stream.add(make_bars("MSFT", closes=[1.0]))
	Backtest(Recorder(), broker).run(stream)

	assert seen == ["AAPL", "MSFT", "timer"]


def test_fill_is_reported_before_the_bar_that_filled_it(broker) -> None:
	seen: list[object] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			seen.append(("bar", bar.close))
			if not self.broker.orders:
				self.buy(bar.instrument, 2.0)

		def on_fill(self, fill: Fill) -> None:
			seen.append(("fill", fill.quantity, self.portfolio.positions["AAPL"].quantity))

		def on_order_update(self, update: OrderUpdate) -> None:
			seen.append((update.status, update.filled_quantity, update.remaining_quantity))

	Backtest(Recorder(), broker).run(make_bars("AAPL", closes=[100.0, 101.0]))

	assert seen == [
		("bar", 100.0),
		("fill", 2.0, 2.0),
		(OrderStatus.FILLED, 2.0, 0.0),
		("bar", 101.0),
	]


def test_cancelled_order_is_reported_to_the_strategy(broker) -> None:
	updates: list[OrderUpdate] = []

	class CancelAtOnce(Strategy):
		def on_bar(self, bar: Bar) -> None:
			self.cancel(self.buy(bar.instrument, 1.0))

		def on_order_update(self, update: OrderUpdate) -> None:
			updates.append(update)

	results = Backtest(CancelAtOnce(), broker).run(make_bars("AAPL", closes=[100.0]))

	assert [(u.timestamp, u.status) for u in updates] == [(T1, OrderStatus.CANCELLED)]
	assert not results.fills


def test_order_placed_on_start_fills_on_the_first_bar(broker, aapl) -> None:
	class BuyOnStart(Strategy):
		def on_start(self) -> None:
			self.buy(aapl, 1.0)

	results = Backtest(BuyOnStart(), broker).run(make_bars("AAPL", closes=[100.0]))

	assert [f.timestamp for f in results.fills] == [T1]


def test_bars_outside_the_tradeable_sessions_are_not_shown(broker) -> None:
	closes: list[float] = []

	class Recorder(Strategy):
		def on_bar(self, bar: Bar) -> None:
			closes.append(bar.close)

	sessions = [
		SessionChange(timestamp=T1, symbol="AAPL", session=Session.PRE_MARKET),
		SessionChange(timestamp=T2, symbol="AAPL", session=Session.REGULAR),
	]
	stream = EventStream()
	stream.add(sessions)
	stream.add(make_bars("AAPL", closes=[100.0, 101.0]))
	Backtest(Recorder(), broker).run(stream)

	assert closes == [101.0]


def test_strategy_that_retries_every_rejected_order_still_finishes(broker) -> None:
	class Stubborn(Strategy):
		def on_bar(self, bar: Bar) -> None:
			self.instrument = bar.instrument
			self.buy(bar.instrument, 1_000_000.0)

		def on_order_update(self, update: OrderUpdate) -> None:
			self.buy(self.instrument, 1_000_000.0)

	results = Backtest(Stubborn(), broker).run(make_bars("AAPL", closes=[100.0, 101.0]))

	assert {o.status for o in results.orders} == {OrderStatus.REJECTED}


def test_cancellation_made_during_the_last_report_is_reported(broker) -> None:
	cancelled: list[str] = []

	class CancelRestAfterFill(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if not self.broker.orders:
				self.buy(bar.instrument, 1.0)
				self.rest = self.buy(bar.instrument, 1.0, limit_price=1.0)

		def on_fill(self, fill: Fill) -> None:
			self.cancel(self.rest)

		def on_order_update(self, update: OrderUpdate) -> None:
			if update.status == OrderStatus.CANCELLED:
				cancelled.append(update.order_id)
				self.last = self.buy(update.instrument, 1_000_000.0)
			elif update.status == OrderStatus.REJECTED:
				rejected.append(update.order_id)

	rejected: list[str] = []
	strategy = CancelRestAfterFill()
	Backtest(strategy, broker).run(make_bars("AAPL", closes=[100.0, 101.0]))

	assert cancelled == [strategy.rest.order_id]
	assert rejected == [strategy.last.order_id]


def test_selling_in_parts_counts_as_one_trade(broker) -> None:
	class BuyOnceSellTwice(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if not self.broker.orders:
				self.buy(bar.instrument, 2.0)
			else:
				self.sell(bar.instrument, 1.0)

	bars = make_bars("AAPL", closes=[100.0, 100.0, 90.0, 130.0])
	results = Backtest(BuyOnceSellTwice(), broker).run(bars)

	assert results.win_rate == pytest.approx(1.0)  # one part lost, the trade as a whole won
	assert results.summary()["closed_trades"] == 1
	assert [*results.orders_table] == [*results.orders[0].to_dict()]
	assert results.trades_table[["symbol", "quantity", "pnl"]].to_dict("records") == [
		{"symbol": "AAPL", "quantity": 2.0, "pnl": pytest.approx(results.realized_pnl)}
	]


def test_yearly_settings_are_passed_to_the_results(broker) -> None:
	bars = make_bars("AAPL", closes=[100.0, 105.0])
	results = Backtest(Strategy(), broker).run(bars, periods_per_year=365, risk_free_rate=0.03)
	assert (results.periods_per_year, results.risk_free_rate) == (365, 0.03)


@pytest.mark.parametrize("symbols", [("AAPL", "MSFT"), ("MSFT", "AAPL")])
def test_cancelling_cannot_use_a_price_from_the_moment_the_order_fills(broker, symbols) -> None:
	class CancelMsftWhenAaplFalls(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if bar.symbol != "AAPL":
				return
			if not self.broker.orders:
				self.order = self.buy(Stock(symbol="MSFT"), 1.0)
			elif bar.close < 100.0:
				self.cancel(self.order)

	bars = {symbol: make_bars(symbol, closes=[100.0, 80.0]) for symbol in symbols}
	stream = EventStream()
	for symbol in symbols:
		stream.add(bars[symbol])
	results = Backtest(CancelMsftWhenAaplFalls(), broker).run(stream)

	assert [order.status for order in results.orders] == [OrderStatus.FILLED]


def test_cancelled_order_without_a_price_at_that_moment_ends_with_it(broker) -> None:
	updates: list[tuple[pd.Timestamp, OrderStatus]] = []
	later = Timestamp("2024-01-02 12:00")

	class CancelOnTimer(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if not self.broker.orders:
				self.order = self.buy(bar.instrument, 1.0)

		def on_timer(self, timer: Timer) -> None:
			self.cancel(self.order)
			assert self.broker.open_orders() == []

		def on_order_update(self, update: OrderUpdate) -> None:
			updates.append((update.timestamp, update.status))

	stream = [*make_bars("AAPL", closes=[100.0, 100.0]), Timer(timestamp=later)]
	stream.sort(key=lambda event: event.timestamp)
	Backtest(CancelOnTimer(), broker).run(stream)

	assert updates == [(later, OrderStatus.CANCELLED)]


def test_order_cancelled_on_end_is_cancelled_in_the_results(broker) -> None:
	class CancelOnEnd(Strategy):
		def on_bar(self, bar: Bar) -> None:
			if not self.broker.orders:
				self.buy(Stock(symbol="MSFT"), 1.0)

		def on_end(self) -> None:
			self.cancel(self.broker.orders[0])

	results = Backtest(CancelOnEnd(), broker).run(make_bars("AAPL", closes=[100.0, 100.0]))

	assert [order.status for order in results.orders] == [OrderStatus.CANCELLED]


def test_gain_on_the_first_bar_counts(broker, make_bar, aapl) -> None:
	class BuyOnStart(Strategy):
		def on_start(self) -> None:
			self.buy(aapl, 100.0)

	bars = [
		make_bar(T1, open=100.0, high=110.0, low=100.0, close=110.0),
		make_bar(T2, open=110.0, high=110.0, low=110.0, close=110.0),
	]
	results = Backtest(BuyOnStart(), broker).run(bars)

	assert results.total_return == pytest.approx(0.1)
	assert results.daily_returns.tolist() == pytest.approx([0.1, 0.0])
