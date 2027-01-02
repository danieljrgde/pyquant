"""Orders placed while a bar was already running can only fill at its close."""

from collections.abc import Callable

import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.events import Timer
from pyquant.market.instrument import Stock
from pyquant.market.prices import Bar
from pyquant.orders import Order, OrderSide, OrderStatus

CLOSE_1, CLOSE_2, CLOSE_3 = (Timestamp(f"2024-01-0{day} 16:00") for day in (2, 3, 4))
NEWS = Timestamp("2024-01-03 14:00")


@pytest.fixture
def place_at(broker: Broker, aapl: Stock):
	"""Factory fixture: moves the clock to a time, and places a buy order then."""

	def _place(time: Timestamp, **options: float) -> Order:
		broker.process(Timer(timestamp=time))
		order = Order.model_validate(
			{"instrument": aapl, "side": OrderSide.BUY, "quantity": 1.0, **options}
		)
		broker.place_order(order)
		return order

	return _place


def fill_prices(broker: Broker) -> list[float]:
	return [fill.price for fill in broker.fills]


@pytest.mark.parametrize("has_earlier_bar", [True, False])
def test_market_order_fills_at_the_close(
	broker, place_at, make_bar: Callable[..., Bar], has_earlier_bar: bool
) -> None:
	if has_earlier_bar:
		broker.process(make_bar(CLOSE_1))
	place_at(NEWS)

	broker.process(make_bar(CLOSE_2, open=100.0, close=102.0))

	assert fill_prices(broker) == [102.0]


def test_bar_that_ends_at_midnight_is_not_taken_for_a_whole_day(broker, place_at, make_bar) -> None:
	broker.process(make_bar(Timestamp("2024-01-02 23:00")))
	place_at(Timestamp("2024-01-02 23:30"))

	broker.process(make_bar(Timestamp("2024-01-03 00:00"), open=100.0, close=102.0))

	assert fill_prices(broker) == [102.0]


def test_limit_order_ignores_a_low_that_may_have_come_before_it(broker, place_at, make_bar) -> None:
	broker.process(make_bar(CLOSE_1))
	order = place_at(NEWS, limit_price=97.0)

	broker.process(make_bar(CLOSE_2, low=95.0, close=102.0))
	assert order.status == OrderStatus.OPEN

	broker.process(make_bar(CLOSE_3, low=95.0, close=102.0))  # this whole bar is later
	assert fill_prices(broker) == [97.0]


def test_stop_order_ignores_a_high_that_may_have_come_before_it(broker, place_at, make_bar) -> None:
	broker.process(make_bar(CLOSE_1))
	order = place_at(NEWS, stop_price=104.0)

	broker.process(make_bar(CLOSE_2, high=105.0, close=102.0))

	assert order.status == OrderStatus.OPEN


def test_bracket_ignores_exits_reached_before_its_entry(broker, place_at, make_bar) -> None:
	broker.process(make_bar(CLOSE_1))
	place_at(NEWS, stop_loss=96.0, take_profit=104.0)

	broker.process(make_bar(CLOSE_2, low=95.0, high=105.0, close=102.0))

	assert fill_prices(broker) == [102.0]


@pytest.mark.parametrize(
	("last_bar", "placed", "bar_time"),
	[
		pytest.param(CLOSE_1, CLOSE_1, CLOSE_2, id="placed when the last bar ended"),
		pytest.param(
			Timestamp("2024-01-03"),
			NEWS,
			Timestamp("2024-01-04"),
			id="bars stamped with their date",
		),
	],
)
def test_order_placed_before_the_bar_started_fills_at_the_open(
	broker, place_at, make_bar, last_bar: Timestamp, placed: Timestamp, bar_time: Timestamp
) -> None:
	broker.process(make_bar(last_bar))
	place_at(placed)

	broker.process(make_bar(bar_time, open=100.0, close=102.0))

	assert fill_prices(broker) == [100.0]
