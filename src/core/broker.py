from datetime import datetime
from decimal import Decimal
from typing import Dict

from core.order import Order
from core.portfolio import Portfolio
from core.trade import Trade


class Broker:
    
    def __init__(self, buy_fee: float = 0.0, sell_fee: float = 0.0, buy_pct_fee: float = 0.0, sell_pct_fee: float = 0.0, min_order_size: int = 1):
        
        # Convert all fees to Decimal
        self.buy_fee = Decimal(str(buy_fee))
        self.sell_fee = Decimal(str(sell_fee))
        self.buy_pct_fee = Decimal(str(buy_pct_fee))
        self.sell_pct_fee = Decimal(str(sell_pct_fee))
        self.min_order_size = Decimal(str(min_order_size))
        
        # Tracking
        self.orders: Dict[str, Order] = {}
        self.trades: Dict[str, Trade] = {}
        
        
        
    #------------------------------#
    #--- ORDER EXECUTION ----------#
    #------------------------------#
    
    def handle_orders(self, timestamp: datetime, portfolio: Portfolio, data_row: Dict):
        for order in self.orders:
            if order.status != "pending": continue
            if order.is_expired(timestamp): order.cancel(); continue
            
            symbol = order.symbol
            total_fees, fees = self.calculate_fees(order, data_row[symbol])
            
            
            if order.is_executable(portfolio.cash, order.quantity, data_row[symbol], total_fees):
                
                # Execute the order and generate a trade
                trade_kwargs = order.execute(data_row[symbol], timestamp, fees, total_fees)
                trade = Trade(**trade_kwargs)
                self.trades.append(trade)
                
                # Handle the trade on the portfolio
                portfolio.update([trade])
    
    
    
    #------------------------------#
    #--- FEES ---------------------#
    #------------------------------#
    
    def calculate_fees(self, order: Order, market_price: Decimal) -> Dict[str, Decimal]:
        fees = {
            "buy_fee": Decimal("0") if order.side == "sell" else self.buy_fee,
            "sell_fee": Decimal("0") if order.side == "buy" else self.sell_fee,
            "buy_pct_fee": Decimal("0") if order.side == "sell" else order.quantity * market_price * self.buy_pct_fee,
            "sell_pct_fee": Decimal("0") if order.side == "buy" else order.quantity * market_price * self.buy_pct_fee,
        }
        total_fees = sum(fees.values())
        return total_fees, fees