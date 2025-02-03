from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Dict
from uuid import uuid4

from core.order import Order, OrderSide


@dataclass
class Trade:
    order: Order                                                     # Reference to the associated order
    price_executed: Decimal                                          # Price at which the trade was executed
    quantity_executed: int                                           # Quantity of units executed
    timestamp: datetime                                              # Time of execution
    commissions: Dict[str, Decimal]                                  # commissions applied to the trade
    total_commissions: Decimal                                       # Total commissions applied to the trade
    id: str = field(default_factory=lambda: str(uuid4()))            # Unique identifier
    
    
    #------------------------------#
    #--- PROPERTIES ---------------#
    #------------------------------#
    
    @property
    def side(self) -> OrderSide:
        return self.order.side
    
    @property
    def symbol(self) -> str:
        return self.order.symbol