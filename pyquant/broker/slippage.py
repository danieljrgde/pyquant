import random
from abc import ABC, abstractmethod
from typing import Dict, Tuple

from pyquant.order import Order, OrderSide

#------------------------------#
#--- BASE SLIPPAGE ------------#
#------------------------------#

class Slippage(ABC):
    """Abstract base class for slippage models."""

    @abstractmethod
    def apply(self, order: Order, bid_price: float, ask_price: float) -> Tuple[float, float]:
        """Calculate the slippage amount (as a percentage or absolute value)."""
        pass



#------------------------------#
#--- FIXED SLIPPAGE -----------#
#------------------------------#

class NoSlippage(Slippage):
    """Applies a fixed slippage percentage (e.g., always 0.1%)."""

    def apply(self, order: Order, bid_price: float, ask_price: float) -> Tuple[float, float]:
        if order.side == OrderSide.BUY:
            execution_price = ask_price
        else: # SELL
            execution_price = bid_price
        return execution_price, 0.0



#------------------------------#
#--- FIXED SLIPPAGE -----------#
#------------------------------#

class FixedSlippage(Slippage):
    """Applies a fixed slippage percentage (e.g., always 0.1%)."""
    
    def __init__(self, slippage_pct: float = 0.001):
        self.slippage_pct = slippage_pct

    def apply(self, order: Order, bid_price: float, ask_price: float) -> Tuple[float, float]:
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
        self.min_slippage = min_slippage
        self.max_slippage = max_slippage

    def apply(self, order: Order, bid_price: float, ask_price: float) -> Tuple[float, float]:
        slippage = random.uniform(self.min_slippage, self.max_slippage)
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
        self.max_slippage = float(str(max_slippage))

    def apply(self, order: Order, bid_price: float, ask_price: float) -> Tuple[float, float]:
        # volume = ohlcv["volume"]
        # order_impact = order.quantity / volume  # Order as % of daily volume
        # return min(self.max_slippage * order_impact, self.max_slippage)  # Max 1% slippage
        pass
