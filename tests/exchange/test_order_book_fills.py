"""How orders share an order book: used shares, and the line of resting orders."""

import pytest
from pandas import Timestamp

from pyquant.exchange.exchange import Exchange
from pyquant.exchange.fill_models import OrderBookFillModel
from pyquant.market.instrument import Stock
from pyquant.market.order_book import BookLevel, BookSnapshot, BookUpdate
from pyquant.market.prices import MarketEvent, Quote, Trade
from pyquant.orders import Order, OrderSide

T1 = Timestamp("2024-01-02")
AAPL = Stock(symbol="AAPL")


@pytest.fixture
def exchange() -> Exchange:
	return Exchange(OrderBookFillModel())


def book(*, bid: float = 99.0, bid_size: float = 5.0, ask: float, ask_size: float) -> BookSnapshot:
	return BookSnapshot(
		instrument=AAPL,
		timestamp=T1,
		bids=[BookLevel(bid, bid_size)],
		asks=[BookLevel(ask, ask_size)],
	)


def quote(*, bid: float, bid_size: float) -> Quote:
	return Quote(instrument=AAPL, timestamp=T1, bid=bid, bid_size=bid_size, ask=101.0, ask_size=5.0)


def trade(price: float, size: float, aggressor: OrderSide | None = None) -> Trade:
	return Trade(instrument=AAPL, timestamp=T1, price=price, size=size, aggressor=aggressor)


def market_buy(quantity: float) -> Order:
	return Order(instrument=AAPL, side=OrderSide.BUY, quantity=quantity)


def limit_buy(quantity: float, limit_price: float) -> Order:
	return Order(instrument=AAPL, side=OrderSide.BUY, quantity=quantity, limit_price=limit_price)


def send(exchange: Exchange, event: MarketEvent, *orders: Order) -> list[tuple[float, float]]:
	"""Match orders against an event and book the fills, as the broker does."""
	exchange.market.update(event)
	fills = []
	for order in orders:
		for fill in exchange.fill_order(order, event):
			order.record_fill(fill.quantity)
			fills.append((fill.quantity, fill.price))
	return fills


def open_orders(exchange: Exchange, *orders: Order) -> None:
	for order in orders:
		exchange.add_order(order)


def test_two_orders_share_what_the_book_shows(exchange) -> None:
	first, second = market_buy(3.0), market_buy(10.0)
	open_orders(exchange, first, second)

	assert send(exchange, book(ask=100.0, ask_size=5.0), first, second) == [
		(3.0, 100.0),
		(2.0, 100.0),
	]


@pytest.mark.parametrize(
	("next_event", "fills"),
	[
		pytest.param(book(ask=100.0, ask_size=5.0), [], id="same snapshot"),
		pytest.param(book(ask=100.0, ask_size=6.0), [(6.0, 100.0)], id="new size"),
		pytest.param(book(ask=100.5, ask_size=5.0), [(5.0, 100.5)], id="new price"),
		pytest.param(
			BookUpdate(instrument=AAPL, timestamp=T1, asks=[BookLevel(100.0, 5.0)]),
			[],
			id="update with the same size",
		),
		pytest.param(
			BookUpdate(instrument=AAPL, timestamp=T1, asks=[BookLevel(100.0, 2.0)]),
			[(2.0, 100.0)],
			id="update with a new size",
		),
	],
)
def test_used_shares_stay_used_until_the_size_changes(exchange, next_event, fills) -> None:
	order = market_buy(20.0)
	open_orders(exchange, order)
	send(exchange, book(ask=100.0, ask_size=5.0), order)

	assert send(exchange, next_event, order) == fills


def test_shares_used_from_a_quote_stay_used(exchange) -> None:
	order = Order(instrument=AAPL, side=OrderSide.SELL, quantity=20.0)
	open_orders(exchange, order)

	assert send(exchange, quote(bid=99.0, bid_size=4.0), order) == [(4.0, 99.0)]
	assert send(exchange, quote(bid=99.0, bid_size=4.0), order) == []


def test_fill_that_was_not_booked_uses_nothing(exchange) -> None:
	refused, accepted = market_buy(5.0), market_buy(5.0)
	open_orders(exchange, refused, accepted)
	event = book(ask=100.0, ask_size=5.0)
	exchange.market.update(event)

	next(exchange.fill_order(refused, event))  # the broker stops here if it can't be paid

	assert [f.quantity for f in exchange.fill_order(accepted, event)] == [5.0]


def test_resting_order_waits_for_the_shares_ahead_of_it(exchange) -> None:
	order = limit_buy(4.0, 99.0)
	open_orders(exchange, order)
	send(exchange, book(bid_size=5.0, ask=100.0, ask_size=5.0), order)

	assert send(exchange, trade(99.0, 3.0), order) == []  # 2 left ahead
	assert send(exchange, trade(99.0, 3.0), order) == [(1.0, 99.0)]
	assert send(exchange, trade(99.0, 8.0), order) == [(3.0, 99.0)]


def test_line_gets_shorter_when_others_cancel_but_never_longer(exchange) -> None:
	order = limit_buy(4.0, 99.0)
	open_orders(exchange, order)
	for bid_size in (5.0, 2.0, 9.0):
		send(exchange, book(bid_size=bid_size, ask=100.0, ask_size=5.0), order)

	assert send(exchange, trade(99.0, 3.0), order) == [(1.0, 99.0)]


def test_trade_past_the_limit_skips_the_line(exchange) -> None:
	order = limit_buy(4.0, 99.0)
	open_orders(exchange, order)
	send(exchange, book(bid_size=5.0, ask=100.0, ask_size=5.0), order)

	assert send(exchange, trade(98.9, 3.0), order) == [(3.0, 99.0)]


@pytest.mark.parametrize(
	"other_trade",
	[
		pytest.param(trade(99.1, 50.0), id="above the limit"),
		pytest.param(trade(99.0, 50.0, OrderSide.BUY), id="started by a buyer"),
	],
)
def test_trade_that_did_not_hit_the_bids_changes_nothing(exchange, other_trade) -> None:
	order = limit_buy(4.0, 99.0)
	open_orders(exchange, order)
	send(exchange, book(bid_size=5.0, ask=100.0, ask_size=5.0), order)

	assert send(exchange, other_trade, order) == []
	assert order.queue_ahead == pytest.approx(5.0)


def test_two_resting_orders_share_one_trade(exchange) -> None:
	first, second = limit_buy(4.0, 99.0), limit_buy(4.0, 99.0)
	open_orders(exchange, first, second)
	send(exchange, book(bid_size=5.0, ask=100.0, ask_size=5.0), first, second)

	assert send(exchange, trade(99.0, 10.0), first, second) == [(4.0, 99.0), (1.0, 99.0)]


def test_order_below_the_quote_waits_until_its_line_is_known(exchange) -> None:
	order = limit_buy(4.0, 98.0)
	open_orders(exchange, order)
	send(exchange, quote(bid=99.0, bid_size=5.0), order)
	assert send(exchange, trade(98.0, 50.0), order) == []

	send(exchange, quote(bid=98.0, bid_size=2.0), order)

	assert send(exchange, trade(98.0, 3.0), order) == [(1.0, 98.0)]


def test_limit_order_takes_first_and_rests_with_what_is_left(exchange) -> None:
	order = limit_buy(8.0, 100.0)
	open_orders(exchange, order)

	assert send(exchange, book(ask=99.5, ask_size=5.0), order) == [(5.0, 99.5)]
	# It is the best bid now, so sellers who come down to it get its price
	assert send(exchange, book(ask=99.8, ask_size=5.0), order) == [(3.0, 100.0)]
