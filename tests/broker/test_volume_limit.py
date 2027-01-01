"""How much of the traded volume your orders can get. Here, that is 10 of 100 shares."""

import pytest
from pandas import Timedelta, Timestamp

from pyquant.broker.broker import Broker
from pyquant.exchange.costs import FixedSlippage, FixedSpread, Slippage, VolumeSlippage
from pyquant.exchange.fill_models import BarFillModel
from pyquant.market.prices import Trade
from pyquant.orders import Order, OrderOptions, OrderSide, OrderStatus, TimeInForce

T1 = Timestamp("2024-01-02")
DAY = Timedelta(days=1)


def open_account(*, volume_limit: float | None = 0.1, slippage: Slippage | None = None) -> Broker:
	return Broker(
		100_000.0,
		commission=[],
		spread=FixedSpread(0.0),
		slippage=slippage or FixedSlippage(0.0),
		volume_limit=volume_limit,
	)


@pytest.fixture
def broker() -> Broker:
	return open_account()


@pytest.fixture
def place(aapl):
	"""Factory fixture: places an order to buy AAPL, at market unless you give prices."""

	def _place(broker: Broker, quantity: float, **options: object) -> Order:
		order = Order.model_validate(
			{"instrument": aapl, "side": OrderSide.BUY, "quantity": quantity, **options}
		)
		broker.place_order(order)
		return order

	return _place


def test_large_order_fills_over_several_bars_at_their_own_prices(broker, place, make_bar) -> None:
	order = place(broker, 25.0)

	for day, price in enumerate([100.0, 101.0, 102.0]):
		broker.process(make_bar(T1 + day * DAY, open=price, volume=100.0))

	assert order.status == OrderStatus.FILLED
	assert [(f.quantity, f.price) for f in broker.fills] == [
		(10.0, 100.0),
		(10.0, 101.0),
		(5.0, 102.0),
	]


@pytest.mark.parametrize(
	"options",
	[
		pytest.param({}, id="market"),
		pytest.param({"limit_price": 100.0}, id="limit"),
		pytest.param({"stop_price": 101.0}, id="stop"),
		pytest.param({"stop_price": 101.0, "limit_price": 102.0}, id="stop limit"),
	],
)
def test_every_order_type_is_limited(broker, place, make_bar, options: OrderOptions) -> None:
	order = place(broker, 25.0, **options)
	broker.process(make_bar(T1, volume=100.0))
	assert (order.status, order.filled_quantity) == (OrderStatus.OPEN, 10.0)


def test_stop_that_was_reached_keeps_filling_below_its_price(broker, place, make_bar) -> None:
	order = place(broker, 15.0, stop_price=104.0)
	broker.process(make_bar(T1, volume=100.0))

	broker.process(make_bar(T1 + DAY, open=96.0, high=97.0, close=96.0, volume=100.0))

	assert order.status == OrderStatus.FILLED
	assert [f.price for f in broker.fills] == [104.0, 96.0]


def test_orders_share_the_volume_of_a_bar_oldest_first(broker, place, make_bar) -> None:
	orders = [place(broker, 6.0) for _ in range(3)]
	broker.process(make_bar(T1, volume=100.0))
	assert [order.filled_quantity for order in orders] == [6.0, 4.0, 0.0]


def test_stop_loss_gets_only_what_its_entry_left_of_the_bar(broker, place, make_bar) -> None:
	place(broker, 6.0, stop_loss=96.0)
	broker.process(make_bar(T1, volume=100.0))
	assert broker.portfolio.quantity_held("AAPL") == pytest.approx(2.0)

	broker.process(make_bar(T1 + DAY, volume=100.0))

	assert broker.portfolio.positions == {}


@pytest.mark.parametrize(
	("time_in_force", "status", "filled"),
	[
		pytest.param(TimeInForce.IOC, OrderStatus.CANCELLED, 10.0, id="takes what there is"),
		pytest.param(TimeInForce.FOK, OrderStatus.CANCELLED, 0.0, id="all or nothing"),
	],
)
def test_order_that_cannot_wait_is_cancelled(
	broker, place, make_bar, time_in_force, status, filled
) -> None:
	order = place(broker, 25.0, time_in_force=time_in_force)
	broker.process(make_bar(T1, volume=100.0))
	assert (order.status, order.filled_quantity) == (status, filled)


def test_slippage_grows_with_the_part_that_fills_in_a_bar(place, make_bar) -> None:
	broker = open_account(slippage=VolumeSlippage(impact=0.1))
	place(broker, 15.0)

	for day in range(2):
		broker.process(make_bar(T1 + day * DAY, volume=100.0))

	# 10% and then 5% of the volume, each with a tenth of that as slippage
	assert [f.price for f in broker.fills] == pytest.approx([101.0, 100.5])


def test_no_limit_fills_everything_even_without_volume(place, make_bar) -> None:
	broker = open_account(volume_limit=None)
	order = place(broker, 500.0)
	broker.process(make_bar(T1, volume=0.0))
	assert order.status == OrderStatus.FILLED


def test_bar_without_volume_fills_nothing_and_warns_once(
	broker, place, make_bar, caplog: pytest.LogCaptureFixture
) -> None:
	order = place(broker, 1.0)

	for day in range(2):
		broker.process(make_bar(T1 + day * DAY, volume=0.0))

	assert order.status == OrderStatus.OPEN
	assert ["symbol=AAPL" in r.getMessage() for r in caplog.records] == [True]


def test_fill_model_can_be_used_again(place, make_bar) -> None:
	model = BarFillModel(FixedSpread(0.0), FixedSlippage(0.0))
	for _ in range(2):
		broker = Broker(100_000.0, commission=[], fill_model=model)
		order = place(broker, 10.0)
		broker.process(make_bar(T1, volume=100.0))
		assert order.status == OrderStatus.FILLED


@pytest.mark.parametrize("volume_limit", [0.0, -0.1, 1.5])
def test_impossible_limit_is_refused(volume_limit) -> None:
	with pytest.raises(ValueError, match="volume_limit"):
		open_account(volume_limit=volume_limit)


# --- TRADES ---


def test_order_gets_the_same_share_of_each_trade(broker, place, aapl) -> None:
	order = place(broker, 25.0)

	for day, price in enumerate([100.0, 101.0, 102.0]):
		broker.process(Trade(instrument=aapl, timestamp=T1 + day * DAY, price=price, size=100.0))

	assert order.status == OrderStatus.FILLED
	assert [(f.quantity, f.price) for f in broker.fills] == [
		(10.0, 100.0),
		(10.0, 101.0),
		(5.0, 102.0),
	]


def test_orders_share_the_volume_of_a_trade(broker, place, aapl) -> None:
	first, second = place(broker, 6.0), place(broker, 6.0, limit_price=100.0)
	broker.process(Trade(instrument=aapl, timestamp=T1, price=100.0, size=100.0))
	assert (first.filled_quantity, second.filled_quantity) == (6.0, 4.0)


def test_trade_without_a_limit_fills_everything(place, aapl) -> None:
	broker = open_account(volume_limit=None)
	order = place(broker, 25.0)
	broker.process(Trade(instrument=aapl, timestamp=T1, price=100.0, size=1.0))
	assert order.status == OrderStatus.FILLED
