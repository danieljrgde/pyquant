"""Short selling, margin, margin calls and the cost of borrowing."""

from collections.abc import Callable

import pytest
from pandas import Timestamp

from pyquant.backtest import Backtest
from pyquant.broker.broker import Broker
from pyquant.broker.commission import Commission, FixedCommission
from pyquant.events import Dividend
from pyquant.exchange.costs import FixedSlippage, FixedSpread
from pyquant.exchange.fill_models import BarFillModel
from pyquant.market.instrument import Currency, Future, Instrument, Option, OptionType, Stock
from pyquant.market.prices import Bar
from pyquant.orders import Order, OrderSide, OrderStatus, OrderUpdate
from pyquant.strategy import Strategy

AAPL = Stock(symbol="AAPL")
MSFT = Stock(symbol="MSFT")
GOLD = Future(symbol="GOLD", contract_size=100.0, initial_margin=1_000.0, maintenance_margin=900.0)
CALL = Option(symbol="CALL", underlying="AAPL", strike=100.0, option_type=OptionType.CALL)


@pytest.fixture
def open_account():
	"""Factory fixture: 10,000 USD, no trading costs, short selling and free borrowing."""

	def _open(
		*,
		leverage: float = 1.0,
		short_selling: bool = True,
		interest_rate: float = 0.0,
		borrow_fee: float = 0.0,
		commission: Commission | tuple[()] = (),
	) -> Broker:
		return Broker(
			10_000.0,
			commission=commission,
			leverage=leverage,
			short_selling=short_selling,
			interest_rate=interest_rate,
			borrow_fee=borrow_fee,
			fill_model=BarFillModel(FixedSpread(0.0), FixedSlippage(0.0)),
		)

	return _open


def show_price(broker: Broker, day: int, price: float, *instruments: Instrument) -> None:
	"""Let a day pass on which each instrument stays at one price."""
	for instrument in instruments:
		broker.process(
			Bar(
				instrument=instrument,
				timestamp=Timestamp(2024, 1, day),
				open=price,
				high=price,
				low=price,
				close=price,
				volume=1e6,
			)
		)
	broker.settle()


def trade(broker: Broker, side: OrderSide, quantity: float, instrument: Instrument = AAPL) -> Order:
	order = Order(instrument=instrument, side=side, quantity=quantity)
	broker.place_order(order)
	return order


def hold(
	broker: Broker, quantity: float, instrument: Instrument = AAPL, *, price: float = 100.0
) -> None:
	"""Open a position at a price on January 2. A negative quantity is short."""
	side = OrderSide.BUY if quantity > 0 else OrderSide.SELL
	order = trade(broker, side, abs(quantity), instrument)
	show_price(broker, 2, price, instrument)
	assert order.status == OrderStatus.FILLED


# --- SHORT SELLING ---


def test_short_sale_gains_when_the_price_falls(open_account: Callable[..., Broker]) -> None:
	broker = open_account()
	hold(broker, -50.0)

	show_price(broker, 3, 80.0, AAPL)

	assert broker.portfolio.total_equity == pytest.approx(11_000.0)


@pytest.mark.parametrize(
	("leverage", "quantity", "status"),
	[
		pytest.param(1.0, 100.0, OrderStatus.FILLED, id="all of the equity"),
		pytest.param(1.0, 101.0, OrderStatus.REJECTED, id="more than the equity"),
		pytest.param(2.0, 200.0, OrderStatus.FILLED, id="twice the equity"),
		pytest.param(2.0, 201.0, OrderStatus.REJECTED, id="more than twice the equity"),
	],
)
def test_short_sale_must_fit_the_margin(open_account, leverage, quantity, status) -> None:
	broker = open_account(leverage=leverage)
	order = trade(broker, OrderSide.SELL, quantity)
	show_price(broker, 2, 100.0, AAPL)
	assert order.status == status


def test_short_sale_is_refused_unless_switched_on(open_account) -> None:
	broker = open_account(short_selling=False)
	hold(broker, 10.0)
	order = trade(broker, OrderSide.SELL, 11.0)

	show_price(broker, 3, 100.0, AAPL)

	assert order.status == OrderStatus.REJECTED
	assert (
		order.status_reason == "not enough to sell: needs 11 AAPL, 10 held (short_selling is off)"
	)


def test_option_cannot_be_sold_short(open_account) -> None:
	broker = open_account()
	order = trade(broker, OrderSide.SELL, 1.0, CALL)
	show_price(broker, 2, 5.0, CALL)
	assert order.status == OrderStatus.REJECTED


def test_money_from_a_short_sale_cannot_be_invested_again(open_account) -> None:
	broker = open_account()
	hold(broker, -60.0)
	show_price(broker, 3, 100.0, MSFT)
	assert broker.portfolio.cash == pytest.approx(16_000.0)
	assert broker.portfolio.buying_power == pytest.approx(4_000.0)

	too_much, fits = (
		trade(broker, OrderSide.BUY, 41.0, MSFT),
		trade(broker, OrderSide.BUY, 40.0, MSFT),
	)

	assert [too_much.status, fits.status] == [OrderStatus.REJECTED, OrderStatus.OPEN]


def test_short_can_be_closed_even_without_free_margin(open_account) -> None:
	broker = open_account()
	hold(broker, -100.0)
	show_price(broker, 3, 120.0, AAPL)
	assert broker.portfolio.margin_available < 0

	order = trade(broker, OrderSide.BUY, 100.0)
	show_price(broker, 4, 120.0, AAPL)

	assert order.status == OrderStatus.FILLED
	assert broker.portfolio.total_equity == pytest.approx(8_000.0)


@pytest.mark.parametrize(
	("quantity", "status"),
	[
		pytest.param(200.0, OrderStatus.FILLED, id="short to equally long"),
		pytest.param(201.0, OrderStatus.REJECTED, id="short to a larger long"),
	],
)
def test_reversing_needs_margin_only_for_the_new_position(open_account, quantity, status) -> None:
	broker = open_account()
	hold(broker, -100.0)
	order = trade(broker, OrderSide.BUY, quantity)
	show_price(broker, 3, 100.0, AAPL)
	assert order.status == status


def test_short_can_be_swapped_for_a_long_in_one_step(open_account) -> None:
	broker = open_account()
	hold(broker, -100.0)
	show_price(broker, 3, 100.0, MSFT)

	cover, buy = trade(broker, OrderSide.BUY, 100.0), trade(broker, OrderSide.BUY, 100.0, MSFT)
	show_price(broker, 4, 100.0, AAPL, MSFT)

	assert [cover.status, buy.status] == [OrderStatus.FILLED] * 2


def test_open_sell_and_buy_of_one_symbol_are_counted_apart(open_account) -> None:
	broker = open_account()
	hold(broker, 100.0)
	show_price(broker, 3, 100.0, MSFT)
	trade(broker, OrderSide.SELL, 100.0)  # frees 10,000
	trade(broker, OrderSide.BUY, 40.0)  # takes 4,000

	fits, too_much = (
		trade(broker, OrderSide.BUY, 60.0, MSFT),
		trade(broker, OrderSide.BUY, 1.0, MSFT),
	)

	assert [fits.status, too_much.status] == [OrderStatus.OPEN, OrderStatus.REJECTED]


def test_commission_of_a_short_sale_needs_margin_too(open_account) -> None:
	broker = open_account(commission=FixedCommission(1.0))
	order = trade(broker, OrderSide.SELL, 100.0)
	show_price(broker, 2, 100.0, AAPL)
	assert order.status == OrderStatus.REJECTED


@pytest.mark.parametrize(
	("quantity", "status"),
	[
		pytest.param(20.0, OrderStatus.FILLED, id="fits"),
		pytest.param(21.0, OrderStatus.REJECTED, id="too much"),
	],
)
def test_foreign_short_uses_margin_in_the_base_currency(open_account, quantity, status) -> None:
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	broker = open_account()
	broker.portfolio.update_fx_rate(Currency.EUR, 2.0)
	hold(broker, -30.0, sap)  # 3,000 EUR, so 6,000 USD
	assert broker.portfolio.margin_used == pytest.approx(6_000.0)

	order = trade(broker, OrderSide.SELL, quantity, sap)
	show_price(broker, 3, 100.0, sap)

	assert order.status == status


# --- FUTURES AND OPTIONS ---


@pytest.mark.parametrize(
	("commission", "status"),
	[
		pytest.param((), OrderStatus.OPEN, id="room for both"),
		pytest.param(FixedCommission(1.0), OrderStatus.REJECTED, id="no room for the fees"),
	],
)
def test_open_orders_for_futures_reserve_margin(open_account, commission, status) -> None:
	broker = open_account(commission=commission)
	show_price(broker, 2, 2_000.0, GOLD)
	trade(broker, OrderSide.BUY, 6.0, GOLD)

	too_much = trade(broker, OrderSide.BUY, 5.0, GOLD)
	# Needs 3,998.50 and its own fee, so only the fee of the first order can be in the way
	order = trade(broker, OrderSide.BUY, 3.9985, GOLD)

	assert (too_much.status, order.status) == (OrderStatus.REJECTED, status)


def test_future_needs_margin_and_no_cash(open_account) -> None:
	broker = open_account()
	hold(broker, 10.0, GOLD, price=2_000.0)  # controls 2 million
	portfolio = broker.portfolio
	assert (portfolio.cash, portfolio.margin_used) == pytest.approx((10_000.0, 10_000.0))

	show_price(broker, 3, 2_000.5, GOLD)

	assert portfolio.cash == pytest.approx(10_000.0)
	assert portfolio.total_equity == pytest.approx(10_500.0)


@pytest.mark.parametrize("side", OrderSide)
def test_future_that_needs_too_much_margin_is_rejected(open_account, side) -> None:
	broker = open_account()
	order = trade(broker, side, 11.0, GOLD)
	show_price(broker, 2, 2_000.0, GOLD)
	assert order.status == OrderStatus.REJECTED
	assert order.status_reason == "insufficient margin: needs 11000.00 USD, 10000.00 left"


def test_future_without_a_given_margin_needs_its_full_value(open_account) -> None:
	broker = open_account()
	order = trade(broker, OrderSide.SELL, 1.0, Future(symbol="ES", contract_size=50.0))
	show_price(broker, 2, 201.0, order.instrument)  # worth 10,050
	assert order.status == OrderStatus.REJECTED


@pytest.mark.parametrize(
	("quantity", "exit_price"),
	[pytest.param(2.0, 2_010.0, id="long"), pytest.param(-2.0, 1_990.0, id="short")],
)
def test_closing_a_future_in_parts_pays_its_profit(open_account, quantity, exit_price) -> None:
	broker = open_account()
	hold(broker, quantity, GOLD, price=2_000.0)
	exit_side = OrderSide.SELL if quantity > 0 else OrderSide.BUY

	trade(broker, exit_side, 1.0, GOLD)
	show_price(broker, 3, exit_price, GOLD)
	assert broker.portfolio.cash == pytest.approx(11_000.0)
	assert broker.portfolio.total_equity == pytest.approx(12_000.0)
	trade(broker, exit_side, 1.0, GOLD)
	show_price(broker, 4, exit_price, GOLD)

	assert broker.portfolio.cash == pytest.approx(12_000.0)
	assert broker.portfolio.positions == {}


def test_leverage_does_not_help_to_buy_options(open_account) -> None:
	broker = open_account(leverage=2.0)
	order = trade(broker, OrderSide.BUY, 101.0, CALL)
	show_price(broker, 2, 100.0, CALL)
	assert order.status == OrderStatus.REJECTED


def test_maintenance_margin_above_the_initial_margin_is_refused() -> None:
	with pytest.raises(ValueError, match="maintenance_margin"):
		Future(symbol="GOLD", initial_margin=1_000.0, maintenance_margin=1_100.0)


# --- MARGIN CALLS ---


@pytest.mark.parametrize(
	("quantity", "safe_price", "low_equity_price"),
	[
		# Equity must stay above 25% of the position's value
		pytest.param(200.0, 67.0, 66.0, id="long"),
		pytest.param(-200.0, 119.0, 121.0, id="short"),
	],
)
def test_margin_call_closes_the_position_at_the_next_price(
	open_account, quantity, safe_price, low_equity_price
) -> None:
	broker = open_account(leverage=2.0)
	hold(broker, quantity)
	show_price(broker, 3, safe_price, AAPL)
	assert broker.open_orders() == []

	show_price(broker, 4, low_equity_price, AAPL)
	[order] = broker.open_orders()
	assert (order.quantity, order.status_reason) == (200.0, "margin call")
	assert broker.portfolio.quantity_held("AAPL") == quantity
	show_price(broker, 5, 90.0, AAPL)

	assert broker.portfolio.positions == {}
	assert broker.fills[-1].price == pytest.approx(90.0)


def test_future_is_closed_below_its_maintenance_margin(open_account) -> None:
	broker = open_account()
	hold(broker, 10.0, GOLD, price=2_000.0)
	show_price(broker, 3, 1_999.0, GOLD)  # equity 9,000, exactly enough
	assert broker.open_orders() == []

	show_price(broker, 4, 1_998.9, GOLD)

	assert len(broker.open_orders()) == 1


def test_margin_call_closes_only_what_it_must_and_the_largest_first(open_account) -> None:
	broker = open_account(leverage=2.0)
	trade(broker, OrderSide.BUY, 60.0, MSFT)
	trade(broker, OrderSide.BUY, 140.0)
	show_price(broker, 2, 100.0, AAPL, MSFT)

	show_price(broker, 3, 66.0, AAPL, MSFT)
	[order] = broker.open_orders()
	assert order.symbol == "AAPL"
	show_price(broker, 4, 66.0, MSFT)  # AAPL has no new price, so it's still closing

	assert broker.open_orders() == [order]


def test_margin_call_cancels_the_exits_of_what_it_closes(open_account) -> None:
	broker = open_account(leverage=2.0)
	broker.place_order(
		Order(
			instrument=AAPL, side=OrderSide.BUY, quantity=200.0, take_profit=150.0, stop_loss=10.0
		)
	)
	show_price(broker, 2, 100.0, AAPL)
	broker.collect_updates()

	show_price(broker, 3, 60.0, AAPL)

	assert [order.status_reason for order in broker.open_orders()] == ["margin call"]
	updates = [u for u in broker.collect_updates() if isinstance(u, OrderUpdate)]
	assert [(u.status, u.reason) for u in updates] == [(OrderStatus.CANCELLED, "margin call")] * 2


def test_loss_beyond_your_money_ends_the_trading(open_account) -> None:
	broker = open_account()
	hold(broker, -100.0)
	show_price(broker, 3, 250.0, AAPL)
	show_price(broker, 4, 250.0, AAPL)
	assert broker.portfolio.total_equity == pytest.approx(-5_000.0)

	order = trade(broker, OrderSide.BUY, 1.0)

	assert order.status == OrderStatus.REJECTED


def test_paid_up_account_never_gets_a_margin_call(open_account) -> None:
	broker = open_account()
	hold(broker, 100.0)
	show_price(broker, 3, 0.01, AAPL)
	assert broker.open_orders() == []


def test_hedge_is_judged_once_both_prices_are_in(open_account) -> None:
	class Hedge(Strategy):
		def on_start(self) -> None:
			self.sell(MSFT, 100.0)
			self.buy(AAPL, 100.0)

	def bar(instrument: Instrument, day: int, price: float) -> Bar:
		return Bar(
			instrument=instrument,
			timestamp=Timestamp(2024, 1, day),
			open=price,
			high=price,
			low=price,
			close=price,
			volume=1e6,
		)

	broker = open_account(leverage=2.0)
	bars = [bar(i, day, price) for day, price in [(2, 100.0), (3, 180.0)] for i in (MSFT, AAPL)]

	results = Backtest(Hedge(), broker).run(bars)

	# After MSFT alone, equity would be 2,000 for 28,000 of positions
	assert results.equity_curve.tolist() == pytest.approx([10_000.0] * 3)  # with the start
	assert broker.open_orders() == []


def test_strategy_hears_that_a_margin_call_cancelled_its_order(open_account, make_bar) -> None:
	reasons = []

	class TakesTooMuchRisk(Strategy):
		def on_start(self) -> None:
			self.buy(AAPL, 200.0, take_profit=500.0)

		def on_order_update(self, update: OrderUpdate) -> None:
			reasons.append((update.timestamp.day, update.reason))

	low = {"open": 60.0, "high": 60.0, "low": 60.0, "close": 60.0}
	bars = [
		make_bar(Timestamp(2024, 1, 2)),
		make_bar(Timestamp(2024, 1, 3), **low),
		make_bar(Timestamp(2024, 1, 4), **low),
	]

	Backtest(TakesTooMuchRisk(), open_account(leverage=2.0)).run(bars)

	# The entry on day 2, its exit on day 3, and the closing order on day 4
	assert reasons == [(2, None), (3, "margin call"), (4, "margin call")]


# --- COST OF BORROWING ---


def test_borrowed_money_costs_interest_for_each_night(open_account) -> None:
	broker = open_account(leverage=2.0, interest_rate=0.0365)
	hold(broker, 200.0)  # borrows 10,000, so 1 per day
	assert broker.portfolio.borrowing_costs == pytest.approx(0.0)

	show_price(broker, 5, 100.0, AAPL)

	assert broker.portfolio.borrowing_costs == pytest.approx(3.0)
	assert broker.portfolio.total_equity == pytest.approx(9_997.0)


def test_borrowed_shares_cost_a_fee(open_account) -> None:
	broker = open_account(interest_rate=0.5, borrow_fee=0.0365)
	hold(broker, -100.0)  # shares worth 10,000, so 1 per day
	show_price(broker, 3, 100.0, AAPL)
	assert broker.portfolio.borrowing_costs == pytest.approx(1.0)


def test_money_from_a_short_sale_does_not_lower_the_loan(open_account) -> None:
	broker = open_account(leverage=2.0, interest_rate=0.0365)
	trade(broker, OrderSide.SELL, 50.0, MSFT)
	trade(broker, OrderSide.BUY, 150.0)
	show_price(broker, 2, 100.0, MSFT, AAPL)

	show_price(broker, 3, 100.0, MSFT, AAPL)

	# 15,000 of shares with 10,000 of your own money
	assert broker.portfolio.borrowing_costs == pytest.approx(0.5)


@pytest.mark.parametrize(
	("quantity", "instrument"),
	[pytest.param(100.0, AAPL, id="paid stock"), pytest.param(-10.0, GOLD, id="short future")],
)
def test_nothing_borrowed_costs_nothing(open_account, quantity, instrument) -> None:
	broker = open_account(interest_rate=0.5, borrow_fee=0.5)
	hold(broker, quantity, instrument)
	show_price(broker, 3, 100.5, instrument)
	show_price(broker, 20, 100.5, instrument)
	assert broker.portfolio.borrowing_costs == pytest.approx(0.0)


def test_position_closed_the_same_day_costs_nothing(open_account) -> None:
	broker = open_account(leverage=2.0, interest_rate=0.5)
	hold(broker, 200.0)
	trade(broker, OrderSide.SELL, 200.0)
	broker.process(
		Bar(
			instrument=AAPL,
			timestamp=Timestamp("2024-01-02 15:00"),
			open=100.0,
			high=100.0,
			low=100.0,
			close=100.0,
			volume=1e6,
		)
	)
	broker.settle()

	show_price(broker, 3, 100.0, AAPL)

	assert broker.portfolio.borrowing_costs == pytest.approx(0.0)


def test_short_pays_the_dividend(open_account) -> None:
	broker = open_account()
	hold(broker, -100.0)
	broker.process(Dividend(timestamp=Timestamp(2024, 1, 3), symbol="AAPL", amount_per_share=0.5))
	assert broker.portfolio.total_equity == pytest.approx(9_950.0)


@pytest.mark.parametrize("rates", [(-0.01, 0.0), (0.0, -0.01)])
def test_negative_rate_is_refused(open_account, rates) -> None:
	interest_rate, borrow_fee = rates
	with pytest.raises(ValueError, match="can't be negative"):
		open_account(interest_rate=interest_rate, borrow_fee=borrow_fee)
