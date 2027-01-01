from collections.abc import Iterator

import pytest
from pandas import Timestamp

from pyquant.events import Split
from pyquant.exchange.exchange import Exchange
from pyquant.exchange.fill_models import OrderBookFillModel
from pyquant.market.instrument import Stock
from pyquant.market.order_book import BookSnapshot
from pyquant.market.prices import Trade
from pyquant.orders import Fill, Order, OrderSide, OrderStatus, TimeInForce

T1 = Timestamp("2024-01-02")


@pytest.fixture
def exchange() -> Exchange:
	return Exchange(OrderBookFillModel())


def buy(aapl: Stock, quantity: float, time_in_force: TimeInForce) -> Order:
	return Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=quantity,
		time_in_force=time_in_force,
	)


def match_book(exchange: Exchange, order: Order, book: BookSnapshot) -> Iterator[Fill]:
	exchange.market.update(book)
	return exchange.fill_order(order, book)


def test_fill_or_kill_is_cancelled_when_the_book_is_too_thin(exchange, make_book, aapl) -> None:
	order = buy(aapl, 10.0, TimeInForce.FOK)
	exchange.add_order(order)
	assert list(match_book(exchange, order, make_book(T1, size=6.0))) == []
	assert order.status == OrderStatus.CANCELLED


def test_fill_or_kill_fills_when_the_book_has_enough(exchange, make_book, aapl) -> None:
	order = buy(aapl, 6.0, TimeInForce.FOK)
	exchange.add_order(order)
	assert [f.quantity for f in match_book(exchange, order, make_book(T1, size=6.0))] == [6.0]


def test_immediate_or_cancel_keeps_its_fill_and_drops_the_rest(exchange, make_book, aapl) -> None:
	order = buy(aapl, 10.0, TimeInForce.IOC)
	exchange.add_order(order)

	for fill in match_book(exchange, order, make_book(T1, size=6.0)):
		order.record_fill(fill.quantity)

	assert order.filled_quantity == pytest.approx(6.0)
	assert order.status == OrderStatus.CANCELLED


def test_order_that_the_data_can_never_fill_warns_once(
	exchange, make_bar, aapl, caplog: pytest.LogCaptureFixture
) -> None:
	order = buy(aapl, 10.0, TimeInForce.GTC)
	exchange.add_order(order)

	for _ in range(3):
		assert list(exchange.fill_order(order, make_bar(T1))) == []

	assert [r.levelname for r in caplog.records] == ["WARNING"]
	assert "Bar" in caplog.text


def test_trade_does_not_use_up_an_immediate_or_cancel_order(exchange, make_book, aapl) -> None:
	order = buy(aapl, 5.0, TimeInForce.IOC)
	exchange.add_order(order)
	exchange.market.update(make_book(T1, size=6.0))
	trade = Trade(instrument=aapl, timestamp=T1, price=99.0, size=1.0)

	assert list(exchange.fill_order(order, trade)) == []
	assert order.status == OrderStatus.OPEN

	assert [f.quantity for f in match_book(exchange, order, make_book(T1, size=6.0))] == [5.0]


def test_trades_warn_only_when_there_is_no_book(
	exchange, make_book, aapl, caplog: pytest.LogCaptureFixture
) -> None:
	order = buy(aapl, 5.0, TimeInForce.GTC)
	exchange.add_order(order)
	trade = Trade(instrument=aapl, timestamp=T1, price=99.0, size=1.0)

	exchange.market.update(make_book(T1, size=6.0))
	list(exchange.fill_order(order, trade))
	assert not caplog.records

	exchange.market.books.clear()
	list(exchange.fill_order(order, trade))
	assert "event_type=Trade" in caplog.text


def test_split_rescales_open_orders_but_not_closed_ones(exchange, aapl) -> None:
	def limit_buy() -> Order:
		return Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0, limit_price=90.0)

	resting, closed = limit_buy(), limit_buy()
	exchange.add_order(resting)
	exchange.add_order(closed)
	closed.cancel("no longer wanted")
	exchange.adjust_for_split(Split(timestamp=T1, symbol="AAPL", ratio=2.0))
	assert (resting.quantity, resting.limit_price) == (20.0, 45.0)
	assert (closed.quantity, closed.limit_price) == (10.0, 90.0)
