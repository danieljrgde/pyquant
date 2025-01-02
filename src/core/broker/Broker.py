from typing import List

from broker.Order import Order
from broker.Trade import Trade

from core.portfolio.Portfolio import Portfolio


class Broker:
    
    def __init__(self, buy_fee: float, sell_fee: float, buy_pct_fee: float, sell_pct_fee: float):
        
        # Fees / Commissions
        self.buy_fee = buy_fee
        self.sell_fee = sell_fee
        self.buy_pct_fee = buy_pct_fee
        self.sell_pct_fee = sell_pct_fee
        
        # Track records
        self.orders: List[Order] = []
        self.trades: List[Trade] = []
        
        
    #------------------------------#
    #--- ORDER HANDLING -----------#
    #------------------------------#
        
    def place_order(self, ticker, size, side, limit_price, stop_price, sl_price, tp_price):
        order = Order(ticker, size, side, limit_price, stop_price, sl_price, tp_price)
        self.orders.append(order)
        
    
    def execute_order(self, order: Order, portfolio: Portfolio, ohlcv):
        if order.status != "open":
            return
        
        if order.is_long and not order.is_contingent:
            base_cost = order.size * ohlcv["close"]
            fee = self.buy_fee + (base_cost * self.buy_pct_fee)
            required_cash = base_cost + fee
            if portfolio.cash >= required_cash:
                order.set_status("executed")
        
        elif order.is_long and order.is_contingent:
            base_cost = order.size * ohlcv["close"]
            fee = self.buy_fee + (base_cost * self.buy_pct_fee)
            required_cash = base_cost + fee
            if portfolio.cash >= required_cash and order.limit_price >= ohlcv["low"]:
                order.set_status("executed")
        
        elif order.is_short and not order.is_contingent:
            pass
        
        elif order.is_short and order.is_contingent:
            pass
        
        if order.status == "executed":
            trade = Trade()
            self.trades.append(trade)