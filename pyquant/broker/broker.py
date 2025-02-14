from typing import Dict, List

from pyquant.broker.commission import Commission
from pyquant.broker.slippage import Slippage
from pyquant.broker.spread import Spread
from pyquant.order import Order, OrderSide, OrderStatus
from pyquant.portfolio import Portfolio
from pyquant.trade import Trade


class Broker:
    
    def __init__(self, spread: Spread, slippage: Slippage, commissions: List[Commission], min_order_size: int = 1):
        
        self.spread = spread
        self.slippage = slippage
        self.commissions = commissions
        self.min_order_size = min_order_size
        
        # Tracking
        self.orders: List[Order] = []
        self.trades: List[Trade] = []
       
    
    def place_orders(self, orders: List[Order]) -> None:
        for order in orders:
            if order.quantity < self.min_order_size:
                order.cancel()
            else:
                self.orders.append(order)
                
    
    def execute_orders(self, ohlcv: Dict, portfolio: Portfolio) -> None:
        for order in self.orders:
            if order.status != OrderStatus.PENDING: continue
            if order.is_expired(ohlcv["date"]): order.cancel(); continue
            
            # Obtain execution price
            bid_price, ask_price = self.spread.get_bid_ask(order.symbol, ohlcv)
            execution_price, slippage = self.slippage.apply(order, bid_price, ask_price)
            
            # Calculate commissions
            commissions = { c.__class__.__name__: c.calculate_commission(order, execution_price) for c in self.commissions }
            total_commissions = sum(commissions.values())
            
            if order.is_executable(portfolio.cash, portfolio.holdings, execution_price, total_commissions):
                
                # Execute the order and generate a trade
                order.execute()
                trade = Trade(order, execution_price, order.quantity, ohlcv["date"], commissions=commissions, total_commissions=total_commissions)
                self.trades.append(trade)
                
                # Handle the trade on the portfolio
                portfolio.update([trade])