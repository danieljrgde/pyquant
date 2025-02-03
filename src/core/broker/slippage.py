import random
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, Tuple

from core.order import Order, OrderSide

#------------------------------#
#--- BASE SLIPPAGE ------------#
#------------------------------#

class Slippage(ABC):
    """Abstract base class for slippage models."""

    @abstractmethod
    def apply(self, order: Order, bid_price: Decimal, ask_price: Decimal) -> Tuple[Decimal, Decimal]:
        """Calculate the slippage amount (as a percentage or absolute value)."""
        pass



#------------------------------#
#--- FIXED SLIPPAGE -----------#
#------------------------------#

class FixedSlippage(Slippage):
    """Applies a fixed slippage percentage (e.g., always 0.1%)."""
    
    def __init__(self, slippage_pct: float):
        self.slippage_pct = Decimal(str(slippage_pct))

    def apply(self, order: Order, bid_price: Decimal, ask_price: Decimal) -> Tuple[Decimal, Decimal]:
        if order.side == OrderSide.BUY:
            execution_price = ask_price * (1 + self.slippage_pct)
        else: # SELL
            execution_price = bid_price * (1 - self.slippage_pct)
        return execution_price, self.slippage_pct
    


#------------------------------#
#--- RANDOM SLIPPAGE ----------#
#------------------------------#

class RandomSlippage(Slippage):
    """Random slippage model: applies a random percentage-based slippage."""
    
    def __init__(self, min_slippage: float = -0.002, max_slippage: float = 0.002):
        self.min_slippage = Decimal(str(min_slippage))
        self.max_slippage = Decimal(str(max_slippage))

    def apply(self, order: Order, bid_price: Decimal, ask_price: Decimal) -> Tuple[Decimal, Decimal]:
        slippage = Decimal(str(random.uniform(float(self.min_slippage), float(self.max_slippage))))
        if order.side == OrderSide.BUY:
            execution_price = ask_price * (1 + slippage)
        else: # SELL
            execution_price = bid_price * (1 - slippage)
        return execution_price, slippage



#------------------------------#
#--- VOLUME SLIPPAGE ----------#
#------------------------------#

class VolumeBasedSlippage(Slippage):
    """Slippage based on order size relative to market volume."""
    
    def __init__(self, max_slippage: float = 0.01):  # Max slippage = 1%
        self.max_slippage = Decimal(str(max_slippage))

    def apply(self, order: Order, bid_price: Decimal, ask_price: Decimal) -> Tuple[Decimal, Decimal]:
        volume = Decimal(str(data_row["volume"]))
        order_impact = order.quantity / volume  # Order as % of daily volume
        return min(self.max_slippage * order_impact, self.max_slippage)  # Max 1% slippage
