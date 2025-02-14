from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict
from uuid import uuid4

from pyquant.order import Order, OrderSide


@dataclass
class Trade:
    order: Order                                            # Reference to the associated order
    price: float                                            # Price at which the trade was executed
    quantity: int                                           # Quantity of units executed
    date: datetime                                          # Time of execution
    commissions: Dict[str, float]                           # commissions applied to the trade
    total_commissions: float                                # Total commissions applied to the trade
    id: str = field(default_factory=lambda: str(uuid4()))   # Unique identifier
    
    
    #------------------------------#
    #--- PROPERTIES ---------------#
    #------------------------------#
    
    @property
    def side(self) -> OrderSide:
        return self.order.side
    
    @property
    def symbol(self) -> str:
        return self.order.symbol