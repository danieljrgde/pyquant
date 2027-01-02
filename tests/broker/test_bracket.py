import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.events import Split
from pyquant.exchange.fill_models import OrderBookFillModel
from pyquant.market.instrument import Future
from pyquant.orders import Order, OrderSide, OrderStatus, OrderUpdate

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


@pytest.fixture
def bracket(aapl) -> Order:
	"""Buy at market, take profit at 110, stop out at 90."""
	return Order(
		instrument=aapl, quantity=10.0, side=OrderSide.BUY, take_profit=110.0, stop_loss=90.0
	)


def find_exits(broker: Broker) -> tuple[Order, Order]:
	"""Return the stop-loss and the take-profit order."""
	_, stop_loss, take_profit = broker.orders
	return stop_loss, take_profit


def test_filled_exit_cancels_the_other(broker, bracket, make_bar) -> None:
	broker.place_order(bracket)
	broker.process(make_bar(T1))
	stop_loss, take_profit = find_exits(broker)
	assert take_profit.status == stop_loss.status == OrderStatus.OPEN
	broker.collect_updates()  # the entry's

	broker.process(make_bar(T2, high=112.0))

	assert take_profit.status == OrderStatus.FILLED
	assert stop_loss.status == OrderStatus.CANCELLED
	updates = [u for u in broker.collect_updates() if isinstance(u, OrderUpdate)]
	assert {(u.order_id, u.parent_id, u.status) for u in updates} == {
		(take_profit.order_id, bracket.order_id, OrderStatus.FILLED),
		(stop_loss.order_id, bracket.order_id, OrderStatus.CANCELLED),
	}


def test_stop_wins_when_the_entry_bar_hits_both_exits(broker, bracket, make_bar) -> None:
	broker.place_order(bracket)
	broker.process(make_bar(T1, high=112.0, low=88.0))
	_, take_profit = find_exits(broker)
	assert [f.price for f in broker.fills] == pytest.approx([100.0, 90.0])
	assert take_profit.status == OrderStatus.CANCELLED
	assert not broker.portfolio.positions


@pytest.mark.parametrize(
	("side", "entry_price", "stop_loss", "take_profit"),
	[(OrderSide.BUY, 105.0, 102.0, 120.0), (OrderSide.SELL, 95.0, 98.0, 80.0)],
)
def test_same_bar_stop_ignores_the_open_before_a_stop_entry(
	broker, make_bar, side, entry_price, stop_loss, take_profit
) -> None:
	future = Future(symbol="GC")  # spot instruments can't be sold short
	broker.place_order(
		Order(
			instrument=future,
			side=side,
			quantity=1.0,
			stop_price=entry_price,
			take_profit=take_profit,
			stop_loss=stop_loss,
		)
	)
	broker.process(make_bar(T1, instrument=future, open=100.0, high=106.0, low=94.0, close=100.0))
	assert [f.price for f in broker.fills] == pytest.approx([entry_price, stop_loss])


def test_split_rescales_exits_that_wait_for_the_entry(broker, bracket, make_bar) -> None:
	broker.place_order(bracket)

	broker.process(Split(timestamp=T1, symbol="AAPL", ratio=2.0))
	broker.process(make_bar(T2, open=50.0, high=52.0, low=48.0, close=50.0))

	stop_loss, take_profit = find_exits(broker)
	assert (take_profit.quantity, take_profit.limit_price) == (20.0, 55.0)
	assert (stop_loss.quantity, stop_loss.stop_price) == (20.0, 45.0)


def test_bracket_leg_cannot_be_placed_again_on_its_own(broker, bracket, make_bar) -> None:
	broker.place_order(bracket)
	broker.process(make_bar(T1))

	with pytest.raises(ValueError, match="already placed"):
		broker.place_order(find_exits(broker)[1])


@pytest.mark.parametrize(
	("exit_price", "price_field"),
	[({"take_profit": 110.0}, "limit_price"), ({"stop_loss": 90.0}, "stop_price")],
)
def test_one_exit_is_enough(broker, aapl, make_bar, exit_price, price_field) -> None:
	broker.place_order(Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0, **exit_price))

	broker.process(make_bar(T1))

	[leg] = broker.open_orders("AAPL")
	assert (leg.side, leg.quantity) == (OrderSide.SELL, 10.0)
	assert [getattr(leg, price_field)] == list(exit_price.values())


def test_exits_grow_with_each_partial_fill(make_broker, aapl, make_book) -> None:
	broker = make_broker(fill_model=OrderBookFillModel())
	broker.place_order(
		Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0, take_profit=110.0, stop_loss=90.0)
	)

	quantities = []
	for day, size in ((T1, 6.0), (T2, 3.0)):
		broker.process(make_book(day, size=size))
		quantities.append([leg.quantity for leg in find_exits(broker)])

	assert quantities == [[6.0, 6.0], [9.0, 9.0]]
