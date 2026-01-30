from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from pyquant.order import MarketOrder, OrderSide
from pyquant.portfolio.portfolio import Portfolio
from pyquant.trade import Trade

#------------------------------#
#--- INIT ---------------------#
#------------------------------#

def test_init():
    """Test portfolio initialization."""
    portfolio = Portfolio(initial_cash=10000.0, initial_holdings={'AAPL': 10.0, 'MSFT': 5.0})

    assert portfolio.cash == 10000.0
    assert portfolio.holdings == {'AAPL': 10.0, 'MSFT': 5.0}
    assert hasattr(portfolio, 'history')


def test_init_empty_holdings():
    """Test portfolio initialization with no initial holdings."""
    portfolio = Portfolio(initial_cash=10000.0)

    assert portfolio.cash == 10000.0
    assert portfolio.holdings == {}
    assert hasattr(portfolio, 'history')


#------------------------------#
#--- GET_HOLDING --------------#
#------------------------------#

def test_get_holding():
    """Test getting holdings for existing and non-existent symbols."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0, 'MSFT': 5.0}
    )

    assert portfolio.get_holding('AAPL') == 10.0
    assert portfolio.get_holding('MSFT') == 5.0
    assert portfolio.get_holding('GOOG') == 0.0



#------------------------------#
#--- HANDLE_TRADES ------------#
#------------------------------#

def test_handle_buy_trade():
    """Test handling a buy trade."""
    portfolio = Portfolio(initial_cash=10000.0)

    # Create a buy trade
    now = datetime.now()
    order = MarketOrder(symbol='GOOG', side=OrderSide.BUY, quantity=2, date=now)
    trade = Trade(
        order=order,
        price=1500.0,
        quantity=2,
        date=now,
        commissions={"test": 10.0},
        total_commissions=10.0
    )

    # Execute the buy trade
    portfolio._handle_buy_trade(trade)

    # Check if cash decreased properly
    assert portfolio.cash == 10000.0 - (2.0 * 1500.0) - 10.0
    assert portfolio.holdings['GOOG'] == 2.0


def test_handle_buy_trade_existing_holding():
    """Test handling a buy trade for existing holding."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0}
    )

    # Create a buy trade
    now = datetime.now()
    order = MarketOrder(symbol='AAPL', side=OrderSide.BUY, quantity=5, date=now)
    trade = Trade(
        order=order,
        price=150.0,
        quantity=5,
        date=now,
        commissions={"test": 7.5},
        total_commissions=7.5
    )

    # Execute the buy trade
    portfolio._handle_buy_trade(trade)

    # Check if cash decreased properly and holdings updated
    assert portfolio.cash == 10000.0 - (5.0 * 150.0) - 7.5
    assert portfolio.holdings['AAPL'] == 15.0  # 10 initial + 5 bought


def test_handle_sell_trade():
    """Test handling a sell trade."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0}
    )

    # Create a sell trade
    now = datetime.now()
    order = MarketOrder(symbol='AAPL', side=OrderSide.SELL, quantity=5, date=now)
    trade = Trade(
        order=order,
        price=150.0,
        quantity=5,
        date=now,
        commissions={"test": 7.5},
        total_commissions=7.5
    )

    # Execute the sell trade
    portfolio._handle_sell_trade(trade)

    # Check if cash increased properly and holdings updated
    assert portfolio.cash == 10000.0 + (5.0 * 150.0) - 7.5
    assert portfolio.holdings['AAPL'] == 5.0  # 10 initial - 5 sold


def test_handle_sell_trade_complete_position():
    """Test handling a sell trade that closes the entire position."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'MSFT': 5.0}
    )

    # Create a sell trade
    now = datetime.now()
    order = MarketOrder(symbol='MSFT', side=OrderSide.SELL, quantity=5, date=now)
    trade = Trade(
        order=order,
        price=200.0,
        quantity=5,
        date=now,
        commissions={"test": 8.0},
        total_commissions=8.0
    )

    # Execute the sell trade
    portfolio._handle_sell_trade(trade)

    # Check if cash increased properly and holdings updated
    assert portfolio.cash == 10000.0 + (5.0 * 200.0) - 8.0
    assert 'MSFT' not in portfolio.holdings  # Position should be removed when quantity is 0


def test_update_with_multiple_trades():
    """Test updating portfolio with multiple trades."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0, 'MSFT': 5.0}
    )

    # Mock the history recorder
    portfolio.history = MagicMock()

    # Create multiple trades
    now = datetime.now()
    order1 = MarketOrder(symbol='AAPL', side=OrderSide.SELL, quantity=2, date=now)
    order2 = MarketOrder(symbol='GOOG', side=OrderSide.BUY, quantity=1, date=now)
    order3 = MarketOrder(symbol='MSFT', side=OrderSide.SELL, quantity=3, date=now)

    trades = [
        Trade(
            order=order1,
            price=150.0,
            quantity=2,
            date=now,
            commissions={"test": 5.0},
            total_commissions=5.0
        ),
        Trade(
            order=order2,
            price=1500.0,
            quantity=1,
            date=now,
            commissions={"test": 10.0},
            total_commissions=10.0
        ),
        Trade(
            order=order3,
            price=200.0,
            quantity=3,
            date=now,
            commissions={"test": 6.0},
            total_commissions=6.0
        )
    ]

    # Update portfolio with these trades
    portfolio.update(trades)

    # Check if portfolio state is updated correctly
    assert portfolio.cash == 10000.0 + (2.0 * 150.0) - 5.0 - (1.0 * 1500.0) - 10.0 + (3.0 * 200.0) - 6.0
    assert portfolio.holdings['AAPL'] == 8.0  # 10 initial - 2 sold
    assert portfolio.holdings['GOOG'] == 1.0  # 0 initial + 1 bought
    assert portfolio.holdings['MSFT'] == 2.0  # 5 initial - 3 sold

    # Check if history is recorded for each trade
    assert portfolio.history.record_trade.call_count == 3


#------------------------------#
#--- DIVIDEND_COLLECTION ------#
#------------------------------#

def test_collect_dividends():
    """Test collecting dividends."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0}
    )

    # Mock the history recorder
    portfolio.history = MagicMock()

    date = datetime(2023, 5, 15)

    # Collect dividends for AAPL
    portfolio.collect_dividends('AAPL', 0.5, date)

    # Check if cash increased properly
    assert portfolio.cash == 10000.0 + (10.0 * 0.5)  # 10 shares * $0.5 per share

    # Check if history is recorded
    portfolio.history.record_dividend.assert_called_once_with(
        date, 'AAPL', 0.5, 10.0, 5.0
    )


def test_collect_dividends_no_position():
    """Test collecting dividends for symbol without position."""
    portfolio = Portfolio(initial_cash=10000.0)

    # Mock the history recorder
    portfolio.history = MagicMock()

    date = datetime(2023, 5, 15)

    # Collect dividends for GOOG (no position)
    portfolio.collect_dividends('GOOG', 0.5, date)

    # Check if cash remains the same
    assert portfolio.cash == 10000.0

    # Check if history is not recorded
    portfolio.history.record_dividend.assert_not_called()



#------------------------------#
#--- STOCK_SPLITS -------------#
#------------------------------#

def test_handle_stock_split():
    """Test handling stock split."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0}
    )

    # Mock the history recorder
    portfolio.history = MagicMock()

    date = datetime(2023, 5, 15)

    # Handle 2:1 stock split for AAPL
    portfolio.handle_stock_split('AAPL', 2.0, date)

    # Check if holdings increased properly
    assert portfolio.holdings['AAPL'] == 20.0  # 10 shares * 2.0 split ratio

    # Check if history is recorded
    portfolio.history.record_stock_split.assert_called_once_with(
        date, 'AAPL', 2.0, 10.0, 20.0
    )


def test_handle_stock_split_no_position():
    """Test handling stock split for symbol without position."""
    portfolio = Portfolio(initial_cash=10000.0)

    # Mock the history recorder
    portfolio.history = MagicMock()

    date = datetime(2023, 5, 15)

    # Handle 2:1 stock split for GOOG (no position)
    portfolio.handle_stock_split('GOOG', 2.0, date)

    # Check if holdings remain the same
    assert 'GOOG' not in portfolio.holdings

    # Check if history is not recorded
    portfolio.history.record_stock_split.assert_not_called()


def test_handle_reverse_stock_split():
    """Test handling reverse stock split."""
    portfolio = Portfolio(
        initial_cash=10000.0,
        initial_holdings={'AAPL': 10.0}
    )

    # Mock the history recorder
    portfolio.history = MagicMock()

    date = datetime(2023, 5, 15)

    # Handle 1:2 (0.5) stock split for AAPL
    portfolio.handle_stock_split('AAPL', 0.5, date)

    # Check if holdings decreased properly
    assert portfolio.holdings['AAPL'] == 5.0  # 10 shares * 0.5 split ratio

    # Check if history is recorded
    portfolio.history.record_stock_split.assert_called_once_with(
        date, 'AAPL', 0.5, 10.0, 5.0
    )
