import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.broker.commission import FixedCommission
from pyquant.exchange.costs import FixedSlippage, FixedSpread
from pyquant.exchange.fill_models import OrderBookFillModel
from pyquant.market.instrument import Currency, Future, Stock
from pyquant.market.prices import Bar
from pyquant.orders import Order, OrderSide, OrderStatus, TimeInForce

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


def test_market_buy_fills(broker: Broker, aapl: Stock, make_bar) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)
	broker.process(make_bar(T1))
	assert order.status == OrderStatus.FILLED


def test_market_buy_fills_at_open(broker: Broker, aapl: Stock, make_bar) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)
	broker.process(make_bar(T1, open=100.0, close=102.0))
	fill = broker.fills[-1]
	assert fill.price == pytest.approx(100.0)


def test_partial_fills_share_one_flat_commission(make_broker, aapl: Stock, make_book) -> None:
	broker = make_broker(fill_model=OrderBookFillModel(), commission=FixedCommission(buy_fixed=2.0))
	broker.place_order(Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0))

	for book in (make_book(T1, size=6.0), make_book(T2, size=5.0)):
		broker.process(book)

	assert [(f.quantity, f.commission) for f in broker.fills] == [(6.0, 2.0), (4.0, 0.0)]
	assert broker.portfolio.cash == pytest.approx(10_000.0 - 1_000.0 - 2.0)


def test_immediate_or_cancel_books_its_fill_and_drops_the_rest(
	make_broker, aapl: Stock, make_book
) -> None:
	broker = make_broker(fill_model=OrderBookFillModel())
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		time_in_force=TimeInForce.IOC,
	)
	broker.place_order(order)

	book = make_book(T1, size=6.0)
	broker.process(book)

	assert broker.portfolio.positions["AAPL"].quantity == pytest.approx(6.0)
	assert order.status == OrderStatus.CANCELLED


def test_market_sell_rejects_without_position(broker: Broker, aapl: Stock, make_bar) -> None:
	order = Order(instrument=aapl, side=OrderSide.SELL, quantity=10.0)
	broker.place_order(order)
	broker.process(make_bar(T1))
	assert order.status == OrderStatus.REJECTED


def test_market_buy_rejected_when_insufficient_cash(make_broker, aapl: Stock, make_bar) -> None:
	broker = make_broker(cash={Currency.USD: 100.0})
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=100.0)
	broker.place_order(order)
	broker.process(make_bar(T1, close=100.0))
	assert order.status == OrderStatus.REJECTED


def test_rejected_order_is_logged_with_its_reason(
	broker: Broker, aapl: Stock, make_bar, caplog: pytest.LogCaptureFixture
) -> None:
	order = Order(instrument=aapl, side=OrderSide.SELL, quantity=10.0)
	broker.place_order(order)
	with caplog.at_level("DEBUG", logger="pyquant"):
		broker.process(make_bar(T1))
		broker.collect_updates()
	assert order.order_id in caplog.text
	assert "not enough to sell: needs 10 AAPL, 0 held" in caplog.text


def test_limit_buy_fills_when_low_crosses(broker: Broker, aapl: Stock, make_bar) -> None:
	# Bar low=95 goes below limit=97 → should fill
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		limit_price=97.0,
	)
	broker.place_order(order)
	broker.process(make_bar(T1, low=95.0))
	assert order.status == OrderStatus.FILLED


def test_limit_buy_no_fill_when_low_stays_above(broker: Broker, aapl: Stock, make_bar) -> None:
	# Bar low=95, limit=90 → price never reached 90 → no fill
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		limit_price=90.0,
	)
	broker.place_order(order)
	broker.process(make_bar(T1, low=95.0))
	assert order.status == OrderStatus.OPEN


def test_limit_sell_fills_when_high_crosses(broker: Broker, aapl: Stock, make_bar) -> None:
	# First buy shares
	buy = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(buy)
	broker.process(make_bar(T1))

	# Bar high=105 crosses above limit=103 → sell fills
	sell = Order(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		limit_price=103.0,
	)
	broker.place_order(sell)
	broker.process(make_bar(T2, high=105.0))
	assert sell.status == OrderStatus.FILLED


def test_stop_sell_triggers_when_low_crosses(broker: Broker, aapl: Stock, make_bar) -> None:
	# Buy first
	buy = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(buy)
	broker.process(make_bar(T1))

	# Bar low=88 crosses below stop=90 → stop fill
	stop = Order(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		stop_price=90.0,
	)
	broker.place_order(stop)
	broker.process(make_bar(T2, open=100.0, high=101.0, low=88.0, close=90.0))
	assert stop.status == OrderStatus.FILLED


def test_stop_sell_no_trigger_when_low_stays_above(broker: Broker, aapl: Stock, make_bar) -> None:
	# Buy first
	buy = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(buy)
	broker.process(make_bar(T1))

	# Bar low=92 stays above stop=90 → no fill
	stop = Order(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		stop_price=90.0,
	)
	broker.place_order(stop)
	broker.process(make_bar(T2, low=92.0))
	assert stop.status == OrderStatus.OPEN


def test_day_order_expires_after_the_day_of_its_first_bar(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		limit_price=80.0,
		time_in_force=TimeInForce.DAY,
	)
	broker.place_order(order)
	broker.process(make_bar(T1))
	assert order.status == OrderStatus.OPEN
	broker.process(make_bar(T2))
	assert order.status == OrderStatus.CANCELLED


def test_gtc_order_survives_multiple_bars(broker: Broker, aapl: Stock, make_bar) -> None:
	# Limit at 80 — bar never reaches it → stays open across two bars
	order = Order(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		limit_price=80.0,
		time_in_force=TimeInForce.GTC,
	)
	broker.place_order(order)
	broker.process(make_bar(T1))
	broker.process(make_bar(T2))
	assert order.status == OrderStatus.OPEN


def test_order_placed_twice_is_refused(broker: Broker, aapl: Stock) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)

	with pytest.raises(ValueError, match="already placed"):
		broker.place_order(order)

	assert broker.orders == [order]


def test_cancelled_order_no_longer_fills(broker: Broker, aapl: Stock, make_bar) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)

	broker.cancel_order(order)
	broker.process(make_bar(T1))

	assert order.status == OrderStatus.CANCELLED
	assert not broker.fills


def test_cancelling_a_filled_order_changes_nothing(broker: Broker, aapl: Stock, make_bar) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)
	broker.process(make_bar(T1))

	broker.cancel_order(order)

	assert order.status == OrderStatus.FILLED


def test_order_fills_only_on_events_after_it_was_placed(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	first, second = make_bar(T1), make_bar(T2)
	broker.process(first)
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	broker.place_order(order)

	broker.process(first)
	assert order.status == OrderStatus.OPEN

	broker.process(second)
	assert order.status == OrderStatus.FILLED


def test_order_that_was_never_placed_cannot_be_cancelled(broker: Broker, aapl: Stock) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)

	with pytest.raises(ValueError, match="never placed"):
		broker.cancel_order(order)


def test_trading_costs_something_unless_you_say_so(aapl: Stock, make_bar) -> None:
	def cost_of_buying_ten(broker: Broker) -> float:
		broker.place_order(Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0))
		broker.process(make_bar(T1, open=100.0))
		return 10_000.0 - 1_000.0 - broker.portfolio.cash

	free = Broker(10_000.0, commission=[], spread=FixedSpread(0.0), slippage=FixedSlippage(0.0))

	# Half of 0.05% spread, 0.1% slippage and 0.1% commission on 1,000 USD
	assert cost_of_buying_ten(Broker(10_000.0)) == pytest.approx(2.25, abs=0.01)
	assert cost_of_buying_ten(free) == pytest.approx(0.0)


def test_costs_that_the_fill_model_would_ignore_are_refused() -> None:
	with pytest.raises(ValueError, match="to the fill model"):
		Broker(10_000.0, spread=FixedSpread(0.0), fill_model=OrderBookFillModel())
	with pytest.raises(ValueError, match="to the fill model"):
		Broker(10_000.0, volume_limit=None, fill_model=OrderBookFillModel())


@pytest.mark.parametrize("is_known_before", [True, False], ids=["when placed", "when filling"])
def test_order_for_another_instrument_than_the_data_is_rejected(
	broker: Broker, make_bar, is_known_before: bool
) -> None:
	if is_known_before:
		broker.process(make_bar(T1))
	in_euros = Stock(symbol="AAPL", currency=Currency.EUR)
	order = Order(instrument=in_euros, side=OrderSide.BUY, quantity=10.0)

	broker.place_order(order)
	assert order.status == (OrderStatus.REJECTED if is_known_before else OrderStatus.OPEN)
	broker.process(make_bar(T2))

	assert order.status == OrderStatus.REJECTED
	assert order.status_reason is not None
	assert "currency" in order.status_reason
	assert not broker.fills


def test_future_can_be_closed_after_the_exchange_changed_its_margin(broker: Broker) -> None:
	def flat_bar(timestamp: str, margin: float) -> Bar:
		future = Future(symbol="ES", contract_size=50.0, initial_margin=margin)
		prices = dict.fromkeys(("open", "high", "low", "close"), 100.0)
		return Bar.model_validate(
			{"instrument": future, "timestamp": timestamp, "volume": 1_000.0, **prices}
		)

	first = flat_bar("2024-01-02", margin=1_000.0)
	broker.place_order(Order(instrument=first.instrument, side=OrderSide.BUY, quantity=1.0))
	broker.process(first)
	broker.process(flat_bar("2024-01-03", margin=2_000.0))

	held = broker.portfolio.positions["ES"].instrument
	broker.place_order(Order(instrument=held, side=OrderSide.SELL, quantity=1.0))
	broker.process(flat_bar("2024-01-04", margin=2_000.0))

	assert broker.portfolio.positions == {}


@pytest.mark.parametrize("time_in_force", [TimeInForce.IOC, TimeInForce.FOK])
def test_time_in_force_of_a_stop_order_starts_when_the_stop_is_reached(
	broker: Broker, aapl: Stock, make_bar, time_in_force: TimeInForce
) -> None:
	def place(**prices: float) -> Order:
		fields = {"instrument": aapl, "side": OrderSide.BUY, "quantity": 1.0}
		order = Order.model_validate(fields | {"time_in_force": time_in_force} | prices)
		broker.place_order(order)
		return order

	stop = place(stop_price=110.0)
	stop_limit = place(stop_price=110.0, limit_price=108.0)

	broker.process(make_bar(T1, high=105.0))
	assert (stop.status, stop_limit.status) == (OrderStatus.OPEN, OrderStatus.OPEN)

	broker.process(make_bar(T2, high=112.0))
	assert stop.status == OrderStatus.FILLED
	assert stop_limit.status == OrderStatus.CANCELLED  # reached, but the limit wasn't
