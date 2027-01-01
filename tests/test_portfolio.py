import uuid

import pytest
from pandas import Timestamp

from pyquant.events import Dividend, Split
from pyquant.market.instrument import Currency, Stock
from pyquant.orders import Fill, Order, OrderSide
from pyquant.portfolio import Portfolio

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


def make_fill(
	instrument: Stock,
	side: OrderSide,
	quantity: float,
	price: float,
	commission: float = 0.0,
	ts=T1,
) -> Fill:
	return Fill(
		instrument=instrument,
		side=side,
		quantity=quantity,
		price=price,
		commission=commission,
		timestamp=ts,
		order_id=str(uuid.uuid4()),
	)


def test_buy_opens_long_position(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	pos = portfolio.positions["AAPL"]
	assert pos.quantity == pytest.approx(10.0)


def test_buy_sets_correct_avg_price(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	assert portfolio.positions["AAPL"].avg_entry_price == pytest.approx(100.0)


def test_add_to_position_updates_avg_price(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 120.0, ts=T2))
	# avg = (10*100 + 10*120) / 20 = 110
	assert portfolio.positions["AAPL"].avg_entry_price == pytest.approx(110.0)
	assert portfolio.positions["AAPL"].quantity == pytest.approx(20.0)


def test_sell_closes_position(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 110.0, ts=T2))
	assert "AAPL" not in portfolio.positions


def test_close_records_positive_pnl(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 110.0, ts=T2))
	assert portfolio.realized_pnl == pytest.approx(100.0)  # 10 * (110-100)


def test_close_records_negative_pnl(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 90.0, ts=T2))
	assert portfolio.realized_pnl == pytest.approx(-100.0)  # 10 * (90-100)


def test_partial_close_leaves_residual_position(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.record_fill(make_fill(aapl, OrderSide.SELL, 6.0, 110.0, ts=T2))
	assert portfolio.positions["AAPL"].quantity == pytest.approx(4.0)


def test_buy_reduces_cash(portfolio: Portfolio, aapl: Stock) -> None:
	initial_cash = portfolio.cash
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	assert portfolio.cash == pytest.approx(initial_cash - 10.0 * 100.0)


def test_total_equity_includes_position_value(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.update_price("AAPL", 120.0)
	# cash spent = 10*100 = 1000; position value at 120 = 1200
	assert portfolio.total_equity == pytest.approx(portfolio.cash + 10.0 * 120.0)


def test_leverage_increases_buying_power(aapl: Stock) -> None:
	p = Portfolio(cash={Currency.USD: 10_000.0}, leverage=2.0)
	assert p.buying_power == pytest.approx(20_000.0)


def test_leverage_is_shared_across_currencies(aapl: Stock) -> None:
	p = Portfolio(cash={Currency.USD: 100.0, Currency.EUR: 100.0}, leverage=2.0)
	p.update_fx_rate(Currency.EUR, 1.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 300.0, 1.0))
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	order = Order(instrument=sap, side=OrderSide.BUY, quantity=100.0)

	# Equity is 200, so 2x allows 400 of exposure, and 300 is already used
	assert p.find_shortfall(order, quantity=100.0, price=1.0, commission=0.0) is None
	assert p.find_shortfall(order, quantity=100.0, price=1.01, commission=0.0)


def test_borrowed_foreign_cash_is_converted_to_base(aapl: Stock) -> None:
	p = Portfolio(cash={Currency.USD: 200.0}, leverage=2.0)
	p.update_fx_rate(Currency.EUR, 2.0)
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	p.record_fill(make_fill(sap, OrderSide.BUY, 50.0, 1.0))
	# Equity 200 allows 400 of exposure; 50 EUR is worth 100 USD
	assert p.buying_power == pytest.approx(300.0)


def test_foreign_balance_without_a_rate_raises() -> None:
	p = Portfolio(cash={Currency.USD: 1_000.0, Currency.JPY: 1_000_000.0})
	with pytest.raises(ValueError, match="JPY"):
		_ = p.total_equity


def test_empty_foreign_balance_needs_no_rate() -> None:
	p = Portfolio(cash={Currency.USD: 1_000.0, Currency.JPY: 0.0})
	assert p.total_equity == pytest.approx(1_000.0)


def test_reversing_a_position_realizes_the_old_and_opens_the_new(aapl: Stock) -> None:
	p = Portfolio(1_000.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0, commission=1.0))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 15.0, 110.0, commission=2.0, ts=T2))

	assert p.realized_pnl == pytest.approx(100.0 - 1.0 - 2.0)
	assert p.quantity_held("AAPL") == pytest.approx(-5.0)
	assert p.positions["AAPL"].avg_entry_price == pytest.approx(110.0)


def test_short_position_gains_when_the_price_falls(aapl: Stock) -> None:
	p = Portfolio(1_000.0)
	p.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 100.0))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 90.0))
	p.update_price("AAPL", 80.0)

	assert p.positions["AAPL"].unrealized_pnl == pytest.approx(300.0)
	assert p.total_equity == pytest.approx(1_300.0)


@pytest.mark.parametrize(
	("cash", "base_currency", "expected"),
	[
		pytest.param(100.0, None, Currency.USD, id="amount"),
		pytest.param(100.0, Currency.EUR, Currency.EUR, id="amount in another currency"),
		pytest.param({Currency.GBP: 100.0}, None, Currency.GBP, id="first currency given"),
	],
)
def test_cash_starts_in_the_base_currency(cash, base_currency, expected) -> None:
	p = Portfolio(cash, base_currency=base_currency)

	assert (p.base_currency, p.cash) == (expected, 100.0)


# --- CLOSED TRADES ---


def test_trade_in_several_parts_is_recorded_once(aapl: Stock) -> None:
	p = Portfolio(10_000.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0, commission=1.0, ts=T1))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 5.0, 110.0, commission=1.0, ts=T1))
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 130.0, commission=1.0, ts=T1))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 5.0, 120.0, commission=1.0, ts=T1))
	assert p.closed_trades == []

	p.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 125.0, commission=1.0, ts=T2))

	[trade] = p.closed_trades
	assert trade.instrument == aapl
	assert trade.quantity == pytest.approx(20.0)
	assert trade.entry_price == pytest.approx(115.0)  # 2,300 / 20
	assert trade.exit_price == pytest.approx(120.0)  # 2,400 / 20
	assert (trade.opened_at, trade.closed_at) == (T1, T2)
	assert trade.commission == pytest.approx(5.0)
	assert trade.pnl == pytest.approx(95.0) == p.cash - 10_000.0


def test_closed_part_of_an_open_position_counts_as_realized(aapl: Stock) -> None:
	p = Portfolio(10_000.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 4.0, 110.0))

	assert p.closed_trades == []
	assert p.realized_pnl == pytest.approx(40.0) == p.positions["AAPL"].realized_pnl


def test_reversing_ends_one_trade_and_starts_the_next(aapl: Stock) -> None:
	p = Portfolio(10_000.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0, ts=T1))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 15.0, 110.0, ts=T2))
	p.record_fill(make_fill(aapl, OrderSide.BUY, 5.0, 104.0, ts=T2))

	assert [(t.quantity, t.exit_price, t.opened_at, t.pnl) for t in p.closed_trades] == [
		(10.0, 110.0, T1, 100.0),
		(-5.0, 104.0, T2, 30.0),
	]


def test_trade_across_a_split_uses_the_new_shares(aapl: Stock) -> None:
	p = Portfolio(10_000.0)
	p.record_fill(make_fill(aapl, OrderSide.BUY, 10.0, 100.0))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 5.0, 120.0))
	p.adjust_for_split(Split(timestamp=T2, symbol="AAPL", ratio=2.0))
	p.record_fill(make_fill(aapl, OrderSide.SELL, 10.0, 55.0, ts=T2))

	[trade] = p.closed_trades
	assert (trade.quantity, trade.entry_price) == pytest.approx((20.0, 50.0))
	assert trade.exit_price == pytest.approx(57.5)  # half at 60, half at 55
	assert trade.pnl == pytest.approx(150.0)


def test_foreign_trade_is_in_the_base_currency(aapl: Stock) -> None:
	p = Portfolio({Currency.USD: 0.0, Currency.EUR: 10_000.0})
	p.update_fx_rate(Currency.EUR, 2.0)
	sap = Stock(symbol="SAP", currency=Currency.EUR)
	p.record_fill(make_fill(sap, OrderSide.BUY, 10.0, 100.0, commission=1.0))
	p.record_fill(make_fill(sap, OrderSide.SELL, 10.0, 110.0, commission=1.0))

	[trade] = p.closed_trades
	assert (trade.pnl, trade.commission) == pytest.approx((196.0, 4.0))


def test_totals_follow_every_change() -> None:
	portfolio = Portfolio({Currency.USD: 1_000.0, Currency.EUR: 100.0}, leverage=2.0)
	sap = Stock(symbol="SAP", currency=Currency.EUR)

	def totals() -> tuple[float, float]:
		return portfolio.total_equity, portfolio.margin_used

	portfolio.update_fx_rate(Currency.EUR, 1.0)
	assert totals() == pytest.approx((1_100.0, 0.0))
	portfolio.record_fill(make_fill(sap, OrderSide.BUY, 10.0, 10.0))
	assert totals() == pytest.approx((1_100.0, 50.0))
	portfolio.update_price("SAP", 12.0)
	assert totals() == pytest.approx((1_120.0, 60.0))
	portfolio.update_fx_rate(Currency.EUR, 2.0)
	assert totals() == pytest.approx((1_240.0, 120.0))
	portfolio.record_dividend(Dividend(timestamp=T1, symbol="SAP", amount_per_share=1.0))
	assert totals() == pytest.approx((1_260.0, 120.0))
	portfolio.adjust_for_split(Split(timestamp=T1, symbol="SAP", ratio=2.0))
	assert totals() == pytest.approx((1_260.0, 120.0))
