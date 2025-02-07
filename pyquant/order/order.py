from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict
from uuid import uuid4

#------------------------------#
#--- ENUMS --------------------#
#------------------------------#

class OrderStatus(Enum):
    PENDING = "pending"
    EXECUTED = "executed"
    CANCELLED = "cancelled"


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class TimeInForce(Enum):
    DAY = "Day"
    GTC = "GTC"
    IOC = "IOC"
    FOK = "FOK"
    
    

#------------------------------#
#--- BASE ORDER ---------------#
#------------------------------#

@dataclass
class Order(ABC):
    symbol: str                                             # Asset being traded (e.g., 'AAPL', 'BTC')
    side: OrderSide                                         # Buy or Sell
    quantity: int                                           # Number of units
    timestamp: datetime                                     # When the order was placed
    order_type: OrderType = OrderType.MARKET                # Type of order
    time_in_force: TimeInForce = TimeInForce.DAY            # Order duration
    status: OrderStatus = OrderStatus.PENDING               # Current status
    id: str = field(default_factory=lambda: str(uuid4()))   # Unique identifier                    
    
    
    def _set_status(self, status: OrderStatus) -> None:
        if self.status != OrderStatus.PENDING:
            raise RuntimeError("Order is not in a pending state.")
        self.status = status
        
    
    def is_expired(self, timestamp: datetime) -> bool:
        return self.time_in_force == TimeInForce.DAY and timestamp.date() > self.timestamp.date()


    def cancel(self) -> None:
        self._set_status(OrderStatus.CANCELLED)
        
    
    def execute(self) -> None:
        self._set_status(OrderStatus.EXECUTED)

    
    @abstractmethod
    def is_executable(self, cash: Decimal, holdings: Dict[str, Decimal], execution_price: Decimal, total_commissions: Decimal) -> bool:
        pass
        
       
        
#------------------------------#
#--- MARKET -------------------#
#------------------------------#

@dataclass
class MarketOrder(Order):
    order_type: OrderType = OrderType.MARKET
        
    
    def is_executable(self, cash: Decimal, holdings: Dict[str, Decimal], execution_price: Decimal, total_commissions: Decimal) -> bool:
        if self.side == OrderSide.BUY:
            return cash >= self.quantity * execution_price + total_commissions
        else:  # SELL
            return holdings.get(self.symbol, Decimal('0')) >= self.quantity
            
        

#------------------------------#
#--- LIMIT --------------------#
#------------------------------#

@dataclass(kw_only=True)
class LimitOrder(Order):
    limit_price: Decimal
    order_type: OrderType = OrderType.LIMIT
    
    
    def is_executable(self, cash: Decimal, holdings: Dict[str, Decimal], execution_price: Decimal, total_commissions: Decimal) -> bool:
        if self.side == OrderSide.BUY and self.limit_price >= execution_price:
            return cash >= self.quantity * execution_price + total_commissions
        elif self.side == OrderSide.SELL and self.limit_price <= execution_price:
            return holdings.get(self.symbol, Decimal('0')) >= self.quantity
        return False