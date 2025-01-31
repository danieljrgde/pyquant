from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Dict, Literal
from uuid import uuid4


@dataclass
class Order(ABC):
    symbol: str                                                               # Asset being traded (e.g., 'AAPL', 'BTC')
    side: Literal["buy", "sell"]                                              # Buy or Sell
    quantity: int                                                             # Number of units
    timestamp: datetime                                                       # When the order was placed
    order_type: Literal["market", "limit", "stop", "stop_limit"] = "market"   # Type of order
    time_in_force: Literal["Day", "GTC", "IOC", "FOK"] = "Day"                # Order duration
    status: Literal["pending", "executed", "cancelled"] = "pending"           # Current status
    id: str = field(default_factory=lambda: str(uuid4()))                     # Unique identifier
    
    
    def is_expired(self, timestamp: datetime) -> bool:
        if self.time_in_force == "Day" and timestamp.date() > self.timestamp.date():
            return True
        return False
    
    
    def cancel(self):
        if self.status != "pending":
            raise RuntimeError("Order is not in a pending state.")
        self.status = "cancelled"
        
        
    def execute(self, data_row: Dict) -> Dict:
        if self.status != "pending":
            raise RuntimeError("Order is not in a pending state.")
        self.status = "executed"
        return {
            "order": self,
            "price_executed": Decimal(str(data_row[f"{self.symbol}_open"])),
            "quantity_executed": self.quantity,
            "timestamp": data_row["timestamp"],
        }
        
    
    @abstractmethod
    def is_executable(self, cash: Decimal, price: Decimal, total_fees: Decimal) -> bool:
        pass
            
            
        
#------------------------------#
#--- MARKET -------------------#
#------------------------------#

@dataclass
class MarketOrder(Order):
    order_type: Literal["market"] = "market"
    
    def is_executable(self, cash: Decimal, price: Decimal, total_fees: Decimal) -> bool:
        return cash >= self.quantity * price + total_fees
            
        
    
    

#------------------------------#
#--- LIMIT --------------------#
#------------------------------#

@dataclass
class LimitOrder(Order):
    limit_price: Decimal
    order_type: Literal["limit"] = "limit"
    
    def is_executable(self, cash: Decimal, price: Decimal, total_fees: Decimal) -> bool:
        if self.side == "buy" and price <= self.limit_price:
            return cash >= self.quantity * price + total_fees
        elif self.side == "sell" and price >= self.limit_price:
            return True
        return False
    
    def execute(self, data_row: Dict) -> Dict:
        base_trade_info = super().execute(data_row, timestamp)
        symbol = self.symbol
        open_price = Decimal(str(data_row[f"{symbol}_open"]))
        high_price = Decimal(str(data_row[f"{symbol}_high"]))
        low_price = Decimal(str(data_row[f"{symbol}_low"]))
        
        if self.side == "buy":
            # Fill at limit price if possible, otherwise at open price
            base_trade_info["price_executed"] = min(self.limit_price, open_price) if self.limit_price >= low_price else open_price
        else:  # sell
            # Fill at limit price if possible, otherwise at open price
            base_trade_info["price_executed"] = max(self.limit_price, open_price) if self.limit_price <= high_price else open_price
        
        return base_trade_info
        


#------------------------------#
#--- STOP ---------------------#
#------------------------------#

@dataclass
class StopOrder(Order):
    stop_price: Decimal
    order_type: Literal["stop"] = "stop"
    
    def is_executable(self, cash: Decimal, price: Decimal, total_fees: Decimal) -> bool:
        if self.side == "buy" and price >= self.stop_price:
            return cash >= self.quantity * price + total_fees
        elif self.side == "sell" and price <= self.stop_price:
            return True
        return False
    
    
    
#------------------------------#
#--- STOP-LIMIT ---------------#
#------------------------------#

@dataclass
class StopLimitOrder(Order):
    limit_price: Decimal
    stop_price: Decimal
    order_type: Literal["stop_limit"] = "stop_limit"
    
    def is_executable(self, cash: Decimal, price: Decimal, total_fees: Decimal) -> bool:
        if self.side == "buy" and price >= self.stop_price and price <= self.limit_price:
            return cash >= self.quantity * price + total_fees
        elif self.side == "sell" and price <= self.stop_price and price >= self.limit_price:
            return True
        return False