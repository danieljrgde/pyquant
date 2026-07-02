import uuid

import pytest
from pandas import Timestamp

from pyquant.core.currency import Currency
from pyquant.core.instrument import Stock
from pyquant.core.order import OrderSide
from pyquant.core.trade import Trade
from pyquant.portfolio.portfolio import Portfolio
from pyquant.portfolio.position import Direction

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


def make_trade(
	instrument: Stock,
	side: OrderSide,
	quantity: float,
	price: float,
	commission: float = 0.0,
	ts: Timestamp = T1,
) -> Trade:
	return Trade(
		instrument=instrument,
		side=side,
		quantity=quantity,
		price=price,
		commission=commission,
		timestamp=ts,
		order_id=str(uuid.uuid4()),
	)


# -------------------------------- #
# --- POSITION OPENING ----------- #
# -------------------------------- #


def test_buy_opens_long_position(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	pos = portfolio.positions["AAPL"]
	assert pos.quantity == pytest.approx(10.0)
	assert pos.side == Direction.LONG


def test_buy_sets_correct_avg_price(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	assert portfolio.positions["AAPL"].avg_entry_price == pytest.approx(100.0)


def test_add_to_position_updates_avg_price(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 120.0, ts=T2))
	# avg = (10*100 + 10*120) / 20 = 110
	assert portfolio.positions["AAPL"].avg_entry_price == pytest.approx(110.0)
	assert portfolio.positions["AAPL"].quantity == pytest.approx(20.0)


# -------------------------------- #
# --- POSITION CLOSING ----------- #
# -------------------------------- #


def test_sell_closes_position(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.book_trade(make_trade(aapl, OrderSide.SELL, 10.0, 110.0, ts=T2))
	assert "AAPL" not in portfolio.positions


def test_close_records_positive_pnl(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.book_trade(make_trade(aapl, OrderSide.SELL, 10.0, 110.0, ts=T2))
	assert portfolio.realized_pnl == pytest.approx(100.0)  # 10 * (110-100)


def test_close_records_negative_pnl(portfolio: Portfolio, aapl: Stock) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.book_trade(make_trade(aapl, OrderSide.SELL, 10.0, 90.0, ts=T2))
	assert portfolio.realized_pnl == pytest.approx(-100.0)  # 10 * (90-100)


def test_partial_close_leaves_residual_position(
	portfolio: Portfolio, aapl: Stock
) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.book_trade(make_trade(aapl, OrderSide.SELL, 6.0, 110.0, ts=T2))
	assert portfolio.positions["AAPL"].quantity == pytest.approx(4.0)


# -------------------------------- #
# --- CASH & EQUITY -------------- #
# -------------------------------- #


def test_buy_reduces_cash(portfolio: Portfolio, aapl: Stock) -> None:
	initial_cash = portfolio.cash
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	assert portfolio.cash == pytest.approx(initial_cash - 10.0 * 100.0)


def test_total_equity_includes_position_value(
	portfolio: Portfolio, aapl: Stock
) -> None:
	portfolio.book_trade(make_trade(aapl, OrderSide.BUY, 10.0, 100.0))
	portfolio.update_price("AAPL", 120.0)
	# cash spent = 10*100 = 1000; position value at 120 = 1200
	assert portfolio.total_equity == pytest.approx(portfolio.cash + 10.0 * 120.0)


def test_leverage_increases_buying_power(aapl: Stock) -> None:
	p = Portfolio(balances={Currency.USD: 10_000.0}, leverage=2.0)
	assert p.buying_power == pytest.approx(20_000.0)
