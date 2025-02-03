from typing import Dict, List

from core.broker.commission import Commission
from core.broker.slippage import Slippage
from core.broker.spread import Spread
from core.order import Order, OrderStatus
from core.portfolio import Portfolio
from core.trade import Trade


class Broker:
    
    def __init__(self, spread: Spread, slippage: Slippage, commissions: List[Commission], min_order_size: int = 1):
        
        self.spread = spread
        self.slippage = slippage
        self.commissions = commissions
        self.min_order_size = min_order_size
        
        # Tracking
        self.orders: List[Order] = []
        self.trades: List[Trade] = []
        
            
    
    #------------------------------#
    #--- ORDER EXECUTION ----------#
    #------------------------------#
    
    def add_orders(self, orders: List[Order]) -> None:
        for order in orders:
            if order.quantity >= self.min_order_size:
                self.orders.append(order)
        
    
    def _execute_order(self, order: Order, data_row: Dict) -> None:
        pass
        
        
        
    #------------------------------#
    #--- ORDER EXECUTION ----------#
    #------------------------------#
    
    def handle_orders(self, data_row: Dict, portfolio: Portfolio):
        for order in self.orders:
            if order.status != OrderStatus.PENDING: continue
            if order.is_expired(data_row["timestamp"]): order.cancel(); continue
            
            
            total_fees, fees = self.calculate_fees(order, data_row)
    
            if order.is_executable(portfolio.cash, portfolio.holdings, data_row, total_fees):
                
                # Execute the order and generate a trade
                trade_kwargs = order.execute(data_row)
                trade = Trade(**trade_kwargs, fees=fees, total_fees=total_fees)
                self.trades.append(trade)
                
                # Handle the trade on the portfolio
                portfolio.update([trade])