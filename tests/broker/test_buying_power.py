"""What happens when an order is placed that the portfolio can't pay for."""

from collections.abc import Callable

import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.broker.commission import FixedCommission
from pyquant.market.instrument import Currency, Future, Instrument, Stock
from pyquant.market.prices import Trade
from pyquant.orders import Order, OrderSide, OrderStatus

AAPL = Stock(symbol="AAPL")
MSFT = Stock(symbol="MSFT")


def trade_at(broker: Broker, day: int, price: float, instrument: Instrument = AAPL) -> None:
	"""Let the broker see a price, as the engine does."""
	broker.process(
		Trade(instrument=instrument, timestamp=Timestamp(2024, 1, day), price=price, size=1.0)
	)


def buy(quantity: float, instrument: Instrument = AAPL) -> Order:
	return Order(instrument=instrument, side=OrderSide.BUY, quantity=quantity)


def limit_buy(quantity: float, limit_price: float) -> Order:
	return Order(instrument=AAPL, side=OrderSide.BUY, quantity=quantity, limit_price=limit_price)


def place(broker: Broker, *orders: Order) -> None:
	for order in orders:
		broker.place_order(order)


@pytest.fixture
def broker(make_broker: Callable[..., Broker]) -> Broker:
	"""Has 10,000 USD, and saw both stocks trade at 100."""
	broker = make_broker()
	trade_at(broker, 2, 100.0)
	trade_at(broker, 2, 100.0, MSFT)
	return broker


@pytest.fixture
def holding_broker(broker: Broker, make_bar) -> Broker:
	"""Spent all its money on 100 AAPL."""
	place(broker, buy(100.0))
	broker.process(make_bar(Timestamp(2024, 1, 3)))
	broker.collect_updates()
	assert broker.portfolio.cash == pytest.approx(0.0)
	return broker


@pytest.mark.parametrize(
	("quantity", "status"),
	[
		pytest.param(100.0, OrderStatus.OPEN, id="all the money"),
		pytest.param(100.1, OrderStatus.REJECTED, id="just over"),
	],
)
def test_buy_order_must_fit_the_buying_power(broker, quantity, status) -> None:
	order = buy(quantity)
	place(broker, order)
	assert order.status == status


def test_rejected_order_is_recorded_and_reported(broker) -> None:
	order = buy(150.0)

	place(broker, order)

	assert broker.orders == [order]
	assert broker.open_orders("AAPL") == []
	[update] = broker.collect_updates()
	assert (update.order_id, update.status) == (order.order_id, OrderStatus.REJECTED)
	assert update.reason == "insufficient buying power: needs 15000.00 USD, 10000.00 left"


def test_commission_counts(make_broker) -> None:
	broker = make_broker(commission=FixedCommission(buy_fixed=1.0))
	trade_at(broker, 2, 100.0)
	order = buy(100.0)
	place(broker, order)
	assert order.status == OrderStatus.REJECTED


def test_open_orders_reserve_their_cost(broker) -> None:
	first, second, third = limit_buy(80.0, 50.0), buy(60.0, MSFT), buy(1.0, MSFT)

	place(broker, first, second, third)

	# 4,000 at the limit price plus 6,000 at the last price leaves nothing
	assert [o.status for o in (first, second, third)] == [
		OrderStatus.OPEN,
		OrderStatus.OPEN,
		OrderStatus.REJECTED,
	]


def test_cancelled_order_frees_its_money(broker) -> None:
	first, second = buy(100.0), buy(100.0, MSFT)
	place(broker, first)
	broker.cancel_order(first)

	place(broker, second)

	assert second.status == OrderStatus.OPEN


def test_money_from_a_market_sell_can_be_used_at_once(holding_broker) -> None:
	switch = buy(100.0, MSFT)
	sell = Order(instrument=AAPL, side=OrderSide.SELL, quantity=100.0)

	place(holding_broker, sell, switch)

	assert switch.status == OrderStatus.OPEN


def test_shares_offered_twice_bring_in_money_only_once(holding_broker) -> None:
	def sell_all() -> Order:
		return Order(instrument=AAPL, side=OrderSide.SELL, quantity=100.0)

	order = buy(150.0, MSFT)

	place(holding_broker, sell_all(), sell_all(), order)

	assert order.status == OrderStatus.REJECTED


@pytest.mark.parametrize(
	"sell",
	[
		pytest.param(
			Order(instrument=AAPL, side=OrderSide.SELL, quantity=100.0, limit_price=120.0),
			id="a limit sell may never fill",
		),
		pytest.param(
			Order(instrument=MSFT, side=OrderSide.SELL, quantity=100.0),
			id="nothing held to sell",
		),
	],
)
def test_money_that_may_not_come_does_not_count(holding_broker, sell) -> None:
	order = buy(50.0, MSFT)
	place(holding_broker, sell, order)
	assert order.status == OrderStatus.REJECTED


def test_bracket_that_costs_too_much_is_rejected_at_its_entry(broker) -> None:
	order = Order(
		instrument=AAPL, side=OrderSide.BUY, quantity=150.0, take_profit=110.0, stop_loss=90.0
	)

	place(broker, order)

	assert broker.orders == [order]
	assert order.status == OrderStatus.REJECTED


def test_exits_of_a_short_bracket_reserve_nothing(broker, make_bar) -> None:
	future = Future(symbol="GC")
	short = Order(
		instrument=future,
		side=OrderSide.SELL,
		quantity=10.0,
		take_profit=80.0,
		stop_loss=120.0,
	)
	place(broker, short)
	broker.process(make_bar(Timestamp(2024, 1, 3), instrument=future))
	assert len(broker.open_orders("GC")) == 2

	# The 10 contracts, now at 102, lost 20 and need 1,020 of margin
	order = buy(89.0, MSFT)
	place(broker, order)

	assert order.status == OrderStatus.OPEN


def test_foreign_order_is_checked_in_its_own_currency(make_broker) -> None:
	broker = make_broker(cash={Currency.USD: 1_000.0, Currency.EUR: 500.0})
	broker.portfolio.update_fx_rate(Currency.EUR, 2.0)
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	trade_at(broker, 2, 100.0, sap)
	fits, too_much = buy(5.0, sap), buy(1.0, sap)

	place(broker, fits, too_much)

	assert (fits.status, too_much.status) == (OrderStatus.OPEN, OrderStatus.REJECTED)


@pytest.mark.parametrize(
	("leverage", "euros_ordered", "dollars_left"),
	[
		pytest.param(1.0, 500.0, 1_000.0, id="paid with euros"),
		# Equity is 2,000 USD, so 2x allows 2,000 USD of debt. 100 EUR of it is 200 USD
		pytest.param(2.0, 600.0, 2_800.0, id="partly borrowed"),
	],
)
def test_foreign_order_reserves_other_currencies_only_when_it_borrows(
	make_broker, leverage, euros_ordered, dollars_left
) -> None:
	broker = make_broker(cash={Currency.USD: 1_000.0, Currency.EUR: 500.0}, leverage=leverage)
	broker.portfolio.update_fx_rate(Currency.EUR, 2.0)
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	trade_at(broker, 2, 1.0, sap)
	trade_at(broker, 2, 1.0)
	foreign, too_much, fits = buy(euros_ordered, sap), buy(dollars_left + 1), buy(dollars_left)

	place(broker, foreign, too_much, fits)

	assert [o.status for o in (foreign, too_much, fits)] == [
		OrderStatus.OPEN,
		OrderStatus.REJECTED,
		OrderStatus.OPEN,
	]


def test_order_without_a_known_price_is_checked_when_it_fills(make_broker, make_bar) -> None:
	broker = make_broker()
	order = buy(1_000.0)
	place(broker, order)
	assert order.status == OrderStatus.OPEN

	broker.process(make_bar(Timestamp(2024, 1, 2)))

	assert order.status == OrderStatus.REJECTED


def test_price_jump_after_placing_is_still_caught(broker, make_bar) -> None:
	order = buy(100.0)
	place(broker, order)

	broker.process(make_bar(Timestamp(2024, 1, 3), open=101.0))

	assert order.status == OrderStatus.REJECTED


def test_leverage_is_judged_before_the_close_of_the_bar_is_known(make_broker, make_bar) -> None:
	broker = make_broker(cash=1_000.0, leverage=2.0)
	place(broker, buy(10.0))
	broker.process(make_bar(Timestamp(2024, 1, 2), open=100.0, close=100.0))
	order = buy(9.8)
	place(broker, order)

	# At the open, equity is 1,000, so 980 more fits. At the close it's 950, so it wouldn't
	broker.process(make_bar(Timestamp(2024, 1, 3), open=100.0, low=95.0, close=95.0))

	assert order.status == OrderStatus.FILLED
