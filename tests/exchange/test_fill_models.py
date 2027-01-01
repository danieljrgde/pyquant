import pytest
from pandas import Timestamp

from pyquant.exchange.costs import FixedSlippage, FixedSpread
from pyquant.exchange.fill_models import (
	AutomaticFillModel,
	FillModel,
	OrderBookFillModel,
	TradeFillModel,
)
from pyquant.market.market import Market
from pyquant.market.order_book import BookLevel, BookSnapshot, BookUpdate
from pyquant.market.prices import MarketEvent, Quote, Trade
from pyquant.orders import Fill, Order, OrderSide

T1 = Timestamp("2024-01-02")


@pytest.fixture
def market() -> Market:
	return Market()


@pytest.fixture
def trade_model() -> TradeFillModel:
	"""Estimates 99.5 bid and 100.5 ask around a trade at 100."""
	return TradeFillModel(FixedSpread(0.01), FixedSlippage(0.0))


def fill(model: FillModel, order: Order, event: MarketEvent, market: Market) -> list[Fill]:
	market.update(event)
	fills = model.find_fills(order, event, market)
	assert fills is not None
	return fills


def test_triggered_stop_keeps_filling_after_the_price_recovers(aapl, market) -> None:
	order = Order(instrument=aapl, side=OrderSide.SELL, quantity=10.0, stop_price=95.0)
	model = OrderBookFillModel()

	def book(mid: float) -> BookSnapshot:
		return BookSnapshot(
			instrument=aapl,
			timestamp=T1,
			bids=[BookLevel(mid - 1, 4.0)],
			asks=[BookLevel(mid + 1, 4.0)],
		)

	assert fill(model, order, book(100.0), market) == []
	assert fill(model, order, book(94.0), market)[0].quantity == pytest.approx(4.0)
	assert fill(model, order, book(100.0), market)[0].price == pytest.approx(99.0)


def test_market_order_fills_against_the_updated_book(aapl, make_book, market) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	market.update(make_book(T1, size=6.0))
	update = BookUpdate(
		instrument=aapl, timestamp=T1, asks=[BookLevel(100.0, 2.0), BookLevel(101.0, 2.0)]
	)

	[result] = fill(OrderBookFillModel(), order, update, market)

	assert (result.quantity, result.price) == pytest.approx((4.0, 100.5))


def test_market_order_fills_no_more_than_the_quote_shows(aapl, market) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	quote = Quote(instrument=aapl, timestamp=T1, bid=99.0, bid_size=5.0, ask=100.0, ask_size=3.0)

	[result] = fill(OrderBookFillModel(), order, quote, market)

	assert (result.quantity, result.price) == (3.0, 100.0)


def test_quote_fills_nothing_when_there_is_a_full_book(aapl, make_book, market) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	market.update(make_book(T1, size=6.0))
	quote = Quote(instrument=aapl, timestamp=T1, bid=99.0, bid_size=5.0, ask=100.0, ask_size=3.0)

	market.update(quote)

	assert OrderBookFillModel().find_fills(order, quote, market) is None


@pytest.mark.parametrize(("side", "price"), [(OrderSide.BUY, 100.5), (OrderSide.SELL, 99.5)])
def test_market_order_pays_the_estimated_spread_on_a_trade(
	aapl, market, trade_model, side, price
) -> None:
	order = Order(instrument=aapl, side=side, quantity=10.0)
	trade = Trade(instrument=aapl, timestamp=T1, price=100.0, size=100.0)

	[result] = fill(trade_model, order, trade, market)

	assert (result.quantity, result.price) == pytest.approx((10.0, price))


@pytest.mark.parametrize(
	("limit_price", "fills"),
	[pytest.param(100.4, 0, id="below the ask"), pytest.param(100.5, 1, id="at the ask")],
)
def test_limit_buy_fills_on_a_trade_once_it_reaches_the_ask(
	aapl, market, trade_model, limit_price, fills
) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0, limit_price=limit_price)
	trade = Trade(instrument=aapl, timestamp=T1, price=100.0, size=1.0)

	assert len(fill(trade_model, order, trade, market)) == fills


@pytest.fixture
def automatic_model() -> AutomaticFillModel:
	return AutomaticFillModel(FixedSpread(0.0), FixedSlippage(0.0))


def test_less_detailed_data_cannot_fill_an_order_that_waits_in_line(
	aapl, market, make_bar, automatic_model
) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=50.0, limit_price=99.0)
	quote = Quote(
		instrument=aapl, timestamp=T1, bid=99.0, bid_size=1_000.0, ask=101.0, ask_size=1_000.0
	)
	fill(automatic_model, order, quote, market)  # joins the line behind 1,000 shares

	trade = Trade(instrument=aapl, timestamp=T1, price=99.0, size=10.0)
	assert fill(automatic_model, order, trade, market) == []

	bar = make_bar(T1, low=95.0)
	market.update(bar)
	assert automatic_model.find_fills(order, bar, market) is None


def test_bars_fill_orders_only_until_there_are_trades(
	aapl, market, make_bar, automatic_model
) -> None:
	order = Order(instrument=aapl, side=OrderSide.BUY, quantity=10.0)
	bar, trade = make_bar(T1), Trade(instrument=aapl, timestamp=T1, price=99.0, size=1.0)

	assert [f.price for f in fill(automatic_model, order, bar, market)] == [100.0]
	assert [f.price for f in fill(automatic_model, order, trade, market)] == [99.0]
	assert automatic_model.find_fills(order, bar, market) is None


@pytest.mark.parametrize(
	("side", "prices", "price"),
	[
		pytest.param(OrderSide.BUY, {"stop_price": 103.0}, 103.0, id="buy stop"),
		pytest.param(OrderSide.BUY, {"stop_price": 98.0}, 100.0, id="buy stop, opens past it"),
		pytest.param(OrderSide.SELL, {"stop_price": 97.0}, 97.0, id="sell stop"),
		pytest.param(OrderSide.SELL, {"stop_price": 102.0}, 100.0, id="sell stop, opens past it"),
		pytest.param(
			OrderSide.BUY, {"stop_price": 103.0, "limit_price": 104.0}, 103.0, id="stop limit"
		),
		pytest.param(
			OrderSide.BUY,
			{"stop_price": 98.0, "limit_price": 99.0},
			None,
			id="opens past the limit",
		),
	],
)
def test_stop_fills_on_a_bar_where_the_market_reached_it(
	aapl, market, make_bar, automatic_model, side, prices, price
) -> None:
	order = Order(instrument=aapl, side=side, quantity=1.0, **prices)
	bar = make_bar(T1, open=100.0, high=105.0, low=95.0)

	fills = fill(automatic_model, order, bar, market)

	assert [f.price for f in fills] == ([] if price is None else [price])
