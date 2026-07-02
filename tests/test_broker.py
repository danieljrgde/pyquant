import pytest
from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.core.instrument import Stock
from pyquant.core.order import (
	LimitOrder,
	MarketOrder,
	OrderSide,
	OrderStatus,
	StopOrder,
	TimeInForce,
)

T1 = Timestamp("2024-01-02")
T2 = Timestamp("2024-01-03")


# -------------------------------- #
# --- MARKET ORDERS -------------- #
# -------------------------------- #


def test_market_buy_fills(broker: Broker, aapl: Stock, make_bar) -> None:
	order = MarketOrder(
		instrument=aapl, side=OrderSide.BUY, quantity=10.0, timestamp=T1
	)
	broker.place_order(order)
	broker.settle(make_bar(T1))
	assert order.status == OrderStatus.FILLED


def test_market_buy_fills_at_close(broker: Broker, aapl: Stock, make_bar) -> None:
	order = MarketOrder(
		instrument=aapl, side=OrderSide.BUY, quantity=10.0, timestamp=T1
	)
	broker.place_order(order)
	broker.settle(make_bar(T1, close=102.0))
	fill = broker.fills[-1]
	assert fill.price == pytest.approx(102.0)


def test_market_sell_rejects_without_position(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	order = MarketOrder(
		instrument=aapl, side=OrderSide.SELL, quantity=10.0, timestamp=T1
	)
	broker.place_order(order)
	broker.settle(make_bar(T1))
	assert order.status == OrderStatus.REJECTED


def test_market_buy_rejected_when_insufficient_cash(aapl: Stock, make_bar) -> None:
	from pyquant.broker.broker import Broker
	from pyquant.broker.commission import FixedCommission
	from pyquant.broker.fill_policy import OHLCVFillPolicy
	from pyquant.broker.slippage import FixedSlippage
	from pyquant.broker.spread import FixedSpread
	from pyquant.core.currency import Currency
	from pyquant.portfolio.portfolio import Portfolio

	poor_portfolio = Portfolio(balances={Currency.USD: 100.0})
	poor_broker = Broker(
		fill_policy=OHLCVFillPolicy(
			spread=FixedSpread(spread_pct=0.0),
			slippage=FixedSlippage(slippage_pct=0.0),
		),
		commissions=[FixedCommission(buy_fixed=0.0, sell_fixed=0.0)],
		portfolio=poor_portfolio,
	)
	order = MarketOrder(
		instrument=aapl, side=OrderSide.BUY, quantity=100.0, timestamp=T1
	)
	poor_broker.place_order(order)
	poor_broker.settle(make_bar(T1, close=100.0))
	assert order.status == OrderStatus.REJECTED


# -------------------------------- #
# --- LIMIT ORDERS --------------- #
# -------------------------------- #


def test_limit_buy_fills_when_low_crosses(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# Bar low=95 goes below limit=97 → should fill
	order = LimitOrder(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		timestamp=T1,
		limit_price=97.0,
	)
	broker.place_order(order)
	broker.settle(make_bar(T1, low=95.0))
	assert order.status == OrderStatus.FILLED


def test_limit_buy_no_fill_when_low_stays_above(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# Bar low=95, limit=90 → price never reached 90 → no fill
	order = LimitOrder(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		timestamp=T1,
		limit_price=90.0,
	)
	broker.place_order(order)
	broker.settle(make_bar(T1, low=95.0))
	assert order.status == OrderStatus.OPEN


def test_limit_sell_fills_when_high_crosses(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# First buy shares
	buy = MarketOrder(instrument=aapl, side=OrderSide.BUY, quantity=10.0, timestamp=T1)
	broker.place_order(buy)
	broker.settle(make_bar(T1))

	# Bar high=105 crosses above limit=103 → sell fills
	sell = LimitOrder(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		timestamp=T2,
		limit_price=103.0,
	)
	broker.place_order(sell)
	broker.settle(make_bar(T2, high=105.0))
	assert sell.status == OrderStatus.FILLED


# -------------------------------- #
# --- STOP ORDERS ---------------- #
# -------------------------------- #


def test_stop_sell_triggers_when_low_crosses(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# Buy first
	buy = MarketOrder(instrument=aapl, side=OrderSide.BUY, quantity=10.0, timestamp=T1)
	broker.place_order(buy)
	broker.settle(make_bar(T1))

	# Bar low=88 crosses below stop=90 → stop fill
	stop = StopOrder(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		timestamp=T2,
		stop_price=90.0,
	)
	broker.place_order(stop)
	broker.settle(make_bar(T2, open=100.0, high=101.0, low=88.0, close=90.0))
	assert stop.status == OrderStatus.FILLED


def test_stop_sell_no_trigger_when_low_stays_above(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# Buy first
	buy = MarketOrder(instrument=aapl, side=OrderSide.BUY, quantity=10.0, timestamp=T1)
	broker.place_order(buy)
	broker.settle(make_bar(T1))

	# Bar low=92 stays above stop=90 → no fill
	stop = StopOrder(
		instrument=aapl,
		side=OrderSide.SELL,
		quantity=10.0,
		timestamp=T2,
		stop_price=90.0,
	)
	broker.place_order(stop)
	broker.settle(make_bar(T2, low=92.0))
	assert stop.status == OrderStatus.OPEN


# -------------------------------- #
# --- TIME-IN-FORCE -------------- #
# -------------------------------- #


def test_day_order_expires_on_next_bar(broker: Broker, aapl: Stock, make_bar) -> None:
	order = MarketOrder(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		timestamp=T1,
		time_in_force=TimeInForce.DAY,
	)
	broker.place_order(order)
	broker.settle(make_bar(T2))  # next calendar day → expires
	assert order.status == OrderStatus.CANCELLED


def test_gtc_order_survives_multiple_bars(
	broker: Broker, aapl: Stock, make_bar
) -> None:
	# Limit at 80 — bar never reaches it → stays open across two bars
	order = LimitOrder(
		instrument=aapl,
		side=OrderSide.BUY,
		quantity=10.0,
		timestamp=T1,
		limit_price=80.0,
		time_in_force=TimeInForce.GTC,
	)
	broker.place_order(order)
	broker.settle(make_bar(T1))
	broker.settle(make_bar(T2))
	assert order.status == OrderStatus.OPEN
