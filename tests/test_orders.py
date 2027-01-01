from datetime import date

import pytest
from pandas import Timestamp

from pyquant.orders import Order, OrderSide, OrderStatus, OrderType, TimeInForce

T1 = Timestamp("2024-01-02")


def make_trailing(aapl, side, **trail) -> Order:
	return Order(instrument=aapl, side=side, quantity=10.0, **trail)


def test_sell_trail_follows_highs_and_never_falls(aapl) -> None:
	order = make_trailing(aapl, OrderSide.SELL, trail_amount=5.0)
	assert order.follow_price(100.0) is None
	assert order.follow_price(110.0) == pytest.approx(95.0)  # from the earlier high only
	assert order.follow_price(90.0) == pytest.approx(105.0)
	assert order.follow_price(90.0) == pytest.approx(105.0)


def test_buy_trail_follows_lows_as_a_percentage(aapl) -> None:
	order = make_trailing(aapl, OrderSide.BUY, trail_pct=0.10)
	assert order.follow_price(100.0) is None
	assert order.follow_price(80.0) == pytest.approx(110.0)
	assert order.follow_price(95.0) == pytest.approx(88.0)


def test_split_rescales_a_trailing_stop_and_its_peak(aapl) -> None:
	order = make_trailing(aapl, OrderSide.SELL, trail_amount=4.0)
	order.follow_price(100.0)
	order.adjust_for_split(2.0)
	assert order.quantity == pytest.approx(20.0)
	assert order.follow_price(50.0) == pytest.approx(48.0)


def test_split_rescales_both_prices_of_a_stop_limit(aapl) -> None:
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		stop_price=100.0,
		limit_price=104.0,
	)
	order.adjust_for_split(2.0)
	assert (order.stop_price, order.limit_price) == pytest.approx((50.0, 52.0))


def test_gtd_order_is_good_through_its_expiry_date(aapl) -> None:
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		limit_price=80.0,
		time_in_force=TimeInForce.GTD,
		expiry=date(2024, 1, 5),
		status=OrderStatus.OPEN,
	)
	order.cancel_if_expired(date(2024, 1, 5))
	assert order.status == OrderStatus.OPEN
	order.cancel_if_expired(date(2024, 1, 6))
	assert order.status == OrderStatus.CANCELLED


def test_gtd_order_requires_an_expiry(aapl) -> None:
	with pytest.raises(ValueError, match="expiry"):
		Order(
			instrument=aapl,
			side=OrderSide.BUY,
			quantity=10.0,
			limit_price=80.0,
			time_in_force=TimeInForce.GTD,
		)


@pytest.mark.parametrize(
	("prices", "order_type"),
	[
		pytest.param({}, OrderType.MARKET, id="no price"),
		pytest.param({"limit_price": 90.0}, OrderType.LIMIT, id="limit"),
		pytest.param({"stop_price": 110.0}, OrderType.STOP, id="stop"),
		pytest.param({"limit_price": 112.0, "stop_price": 110.0}, OrderType.STOP_LIMIT, id="both"),
		pytest.param({"trail_pct": 0.1}, OrderType.TRAILING_STOP, id="trail"),
	],
)
def test_prices_decide_the_order_type(aapl, prices, order_type) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=1.0, **prices)

	assert order.order_type == order_type
	assert order.to_dict()["type"] == order_type.value


@pytest.mark.parametrize(
	("side", "prices", "message"),
	[
		pytest.param("BUY", {"stop_price": 1.0, "trail_pct": 0.1}, "only one of", id="two stops"),
		pytest.param("BUY", {"trail_amount": 1.0, "trail_pct": 0.1}, "only one of", id="trails"),
		pytest.param("SELL", {"trail_pct": 0.1, "limit_price": 1.0}, "limit_price", id="limit"),
		pytest.param("BUY", {"take_profit": 90.0, "stop_loss": 110.0}, "above", id="buy exits"),
		pytest.param("SELL", {"take_profit": 110.0, "stop_loss": 90.0}, "above", id="sell exits"),
	],
)
def test_prices_that_contradict_each_other_are_refused(aapl, side, prices, message) -> None:
	with pytest.raises(ValueError, match=message):
		Order(instrument=aapl, side=OrderSide(side), quantity=1.0, **prices)
