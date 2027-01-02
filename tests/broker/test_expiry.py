"""What happens to options and futures after their last day, which is Friday 5 January here."""

import logging
from datetime import date

import pytest
from pandas import Timestamp

from pyquant.backtest import Backtest
from pyquant.broker.broker import Broker
from pyquant.broker.commission import FixedCommission
from pyquant.events import Split, Timer
from pyquant.market.instrument import Future, Instrument, Option, OptionType
from pyquant.market.prices import Bar
from pyquant.orders import Order, OrderSide, OrderStatus
from pyquant.strategy import Strategy

# Days of January 2024
THURSDAY = 4
FRIDAY = 5
MONDAY = 8

CALL = Option(
	symbol="AAPL C100",
	underlying="AAPL",
	strike=100.0,
	option_type=OptionType.CALL,
	contract_size=100.0,
	expiry=date(2024, 1, FRIDAY),
)
FUTURE = Future(symbol="GC", contract_size=10.0, initial_margin=500.0, expiry=date(2024, 1, FRIDAY))


def january(day: int):
	return Timestamp(2024, 1, day)


def flat_bar(instrument: Instrument, day: int, price: float) -> Bar:
	return Bar(
		instrument=instrument,
		timestamp=january(day),
		open=price,
		high=price,
		low=price,
		close=price,
		volume=1_000_000.0,
	)


def place(
	broker: Broker,
	instrument: Instrument,
	quantity: float,
	side: OrderSide = OrderSide.BUY,
	**options: object,
) -> Order:
	order = Order.model_validate(
		{"instrument": instrument, "side": side, "quantity": quantity, **options}
	)
	broker.place_order(order)
	return order


def test_option_pays_what_it_is_worth_at_the_last_price_of_the_underlying(broker, aapl) -> None:
	place(broker, CALL, 2.0)
	broker.process(flat_bar(CALL, THURSDAY, 5.0))
	broker.process(flat_bar(aapl, FRIDAY, 112.0))

	broker.process(flat_bar(aapl, MONDAY, 90.0))  # too late to matter

	assert broker.portfolio.positions == {}
	# 2 contracts of 100 shares: bought at 5 and worth 12
	assert broker.portfolio.cash == pytest.approx(10_000.0 + 2 * 100 * (12.0 - 5.0))
	assert broker.portfolio.closed_trades[0].pnl == pytest.approx(1_400.0)


def test_option_can_still_be_traded_on_its_last_day(broker, aapl) -> None:
	broker.process(flat_bar(aapl, THURSDAY, 100.0))
	place(broker, CALL, 1.0)
	broker.process(flat_bar(CALL, FRIDAY, 5.0))
	assert broker.portfolio.quantity_held(CALL.symbol) == pytest.approx(1.0)


def test_worthless_option_loses_its_whole_price(broker, aapl) -> None:
	place(broker, CALL, 1.0)
	broker.process(flat_bar(CALL, THURSDAY, 5.0))
	broker.process(flat_bar(aapl, FRIDAY, 95.0))
	broker.process(Timer(timestamp=january(MONDAY)))

	assert broker.fills[-1].price == pytest.approx(0.0)
	assert broker.portfolio.total_equity == pytest.approx(9_500.0)


def test_option_without_prices_of_its_underlying_ends_at_its_own_price(broker, caplog) -> None:
	place(broker, CALL, 1.0)
	broker.process(flat_bar(CALL, THURSDAY, 5.0))

	with caplog.at_level(logging.WARNING):
		broker.process(Timer(timestamp=january(MONDAY)))

	assert broker.fills[-1].price == pytest.approx(5.0)
	assert "Add prices of the underlying" in caplog.text


@pytest.mark.parametrize(
	("side", "gain"), [(OrderSide.BUY, 300.0), (OrderSide.SELL, -300.0)], ids=["long", "short"]
)
def test_future_ends_at_its_last_price(broker, side, gain) -> None:
	place(broker, FUTURE, 1.0, side)
	broker.process(flat_bar(FUTURE, THURSDAY, 50.0))
	broker.process(flat_bar(FUTURE, FRIDAY, 80.0))
	broker.process(Timer(timestamp=january(MONDAY)))

	assert broker.portfolio.positions == {}
	assert broker.portfolio.cash == pytest.approx(10_000.0 + gain)


def test_expiry_costs_no_commission_and_says_why_it_closed(make_broker) -> None:
	broker = make_broker(commission=FixedCommission(3.0))
	place(broker, FUTURE, 1.0)
	broker.process(flat_bar(FUTURE, THURSDAY, 50.0))
	broker.collect_updates()

	broker.process(Timer(timestamp=january(MONDAY)))

	fill, update = broker.collect_updates()
	assert (fill.quantity, fill.commission, fill.timestamp) == (1.0, 0.0, january(MONDAY))
	assert (update.status, update.reason) == (OrderStatus.FILLED, "expired")


def test_open_orders_for_an_expired_contract_are_cancelled(broker, aapl) -> None:
	broker.process(flat_bar(FUTURE, THURSDAY, 50.0))
	expired = place(broker, FUTURE, 1.0, limit_price=40.0)
	other = place(broker, aapl, 1.0, limit_price=40.0)

	broker.process(flat_bar(FUTURE, MONDAY, 30.0))

	assert (expired.status, expired.status_reason) == (
		OrderStatus.CANCELLED,
		"the contract expired",
	)
	assert broker.open_orders() == [other]
	assert broker.fills == []


@pytest.mark.parametrize("side", OrderSide)
def test_new_order_for_an_expired_contract_is_rejected(broker, side) -> None:
	broker.process(flat_bar(FUTURE, MONDAY, 50.0))
	order = place(broker, FUTURE, 1.0, side)
	assert (order.status, order.status_reason) == (OrderStatus.REJECTED, "GC has expired")


def test_split_warns_that_the_strike_stays_the_same(broker, caplog) -> None:
	place(broker, CALL, 1.0)
	broker.process(flat_bar(CALL, THURSDAY, 5.0))

	with caplog.at_level(logging.WARNING):
		broker.process(Split(timestamp=january(FRIDAY), symbol="MSFT", ratio=2.0))
		assert caplog.text == ""
		broker.process(Split(timestamp=january(FRIDAY), symbol="AAPL", ratio=2.0))

	assert "doesn't adjust the strike" in caplog.text


@pytest.mark.parametrize(
	("option_type", "underlying", "expected"),
	[
		(OptionType.CALL, 110.0, 10.0),
		(OptionType.CALL, 90.0, 0.0),
		(OptionType.PUT, 90.0, 10.0),
		(OptionType.PUT, 110.0, 0.0),
	],
)
def test_settlement_price_of_an_option(option_type, underlying, expected) -> None:
	option = CALL.model_copy(update={"option_type": option_type})
	assert option.settlement_price({"AAPL": underlying}) == pytest.approx(expected)


def test_contract_without_expiry_never_ends() -> None:
	assert not Future(symbol="GC").is_expired(date(2100, 1, 1))


def test_contract_is_settled_when_the_data_ends_on_its_last_day(broker, aapl) -> None:
	class BuyOneCall(Strategy):
		def on_start(self) -> None:
			self.buy(CALL, 1.0)

	bars = [
		flat_bar(CALL, THURSDAY, 5.0),
		flat_bar(CALL, FRIDAY, 11.0),
		flat_bar(aapl, FRIDAY, 112.0),
	]
	results = Backtest(BuyOneCall(), broker).run(bars)

	assert [trade.exit_price for trade in results.closed_trades] == [12.0]
	assert results.equity_curve.index.is_unique
	assert results.equity_curve.iloc[-1] == pytest.approx(10_000.0 + 100 * (12.0 - 5.0))


def test_contract_that_has_days_left_stays_open_when_the_data_ends(broker) -> None:
	class BuyOneCall(Strategy):
		def on_start(self) -> None:
			self.buy(CALL, 1.0)

	results = Backtest(BuyOneCall(), broker).run([flat_bar(CALL, THURSDAY, 5.0)])

	assert results.closed_trades == []
	assert broker.portfolio.quantity_held(CALL.symbol) == pytest.approx(1.0)
