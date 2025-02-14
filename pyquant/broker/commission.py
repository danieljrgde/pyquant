from abc import ABC, abstractmethod
from typing import Dict, List, Tuple

from pyquant.order import Order, OrderSide, OrderType

#------------------------------#
#--- BASE COMMISSION ----------#
#------------------------------#

class Commission(ABC):

    @abstractmethod
    def calculate_commission(self, order: Order, execution_price: float) -> float:
        pass



#------------------------------#
#--- FIXED COMMISSION ---------#
#------------------------------#

class FixedCommission(Commission):
    
    def __init__(self, buy_fixed: float, sell_fixed: float):
        self.buy_fixed = buy_fixed
        self.sell_fixed = sell_fixed
        

    def calculate_commission(self, order: Order, execution_price: float) -> float:
        if order.side == OrderSide.BUY:
            return self.buy_fixed
        else:  # SELL
            return self.sell_fixed
    


#------------------------------#
#--- PERCENTAGE COMMISSION ----#
#------------------------------#

class PercentageCommission(Commission):
    
    def __init__(self, buy_pct: float, sell_pct: float):
        self.buy_pct = buy_pct
        self.sell_pct = sell_pct
        

    def calculate_commission(self, order: Order, execution_price: float) -> float:
        if order.side == OrderSide.BUY:
            return execution_price * order.quantity * self.buy_pct
        else:  # SELL
            return execution_price * order.quantity * self.sell_pct
    


#------------------------------#
#--- MAKER TAKER COMMISSION ---#
#------------------------------#

class MakerTakerCommission(Commission):
    
    def __init__(self, maker_pct: float, taker_pct: float):
        self.maker_pct = maker_pct
        self.taker_pct = taker_pct
        

    def calculate_commission(self, order: Order, execution_price: float) -> float:
        pct = self.maker_pct if order.order_type == OrderType.LIMIT else self.taker_pct
        return pct * order.quantity * execution_price
    
    

#------------------------------#
#--- TIERED COMMISSION --------#
#------------------------------# 

class TieredCommission(Commission):
    
    def __init__(self, tiers: List[Tuple[float, float]]):
        self.tiers = sorted(tiers, key=lambda x: x[0])
    
    def calculate_commission(self, order: Order, execution_price: float) -> float:
        trade_value = order.quantity * execution_price
        for threshold, pct in reversed(self.tiers):
            if trade_value >= threshold:
                return trade_value * pct
        return 0.0
