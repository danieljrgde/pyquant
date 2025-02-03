from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, List, Tuple

from core.order import Order, OrderSide

#------------------------------#
#--- BASE COMMISSION ----------#
#------------------------------#

class Commission(ABC):

    @abstractmethod
    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        pass



#------------------------------#
#--- FIXED COMMISSION ---------#
#------------------------------#

class FixedCommission(Commission):
    
    def __init__(self, buy_fixed: Decimal, sell_fixed: Decimal):
        self.buy_fixed = buy_fixed
        self.sell_fixed = sell_fixed
        

    @abstractmethod
    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        if order.side == OrderSide.BUY:
            return self.buy_fixed
        else:  # SELL
            return self.sell_fixed
    


#------------------------------#
#--- PERCENTAGE COMMISSION ----#
#------------------------------#

class PercentageCommission(Commission):
    
    def __init__(self, buy_pct: Decimal, sell_pct: Decimal):
        self.buy_pct = buy_pct
        self.sell_pct = sell_pct
        

    @abstractmethod
    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        pass
    


#------------------------------#
#--- MAKER TAKER COMMISSION ---#
#------------------------------#

class MakerTakerCommission(Commission):
    
    def __init__(self, buy_pct: Decimal, sell_pct: Decimal):
        self.buy_pct = buy_pct
        self.sell_pct = sell_pct
        

    @abstractmethod
    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        pass
    
    

#------------------------------#
#--- TIERED COMMISSION --------#
#------------------------------# 

class TieredCommission(Commission):
    
    def __init__(self, tiers: List[Tuple[float, float]]):
        self.tiers = sorted(tiers, key=lambda x: x[0])
    
    def calculate(self, order, execution_price):
        trade_value = order.quantity * execution_price
        for threshold, pct in reversed(self.tiers):
            if trade_value >= threshold:
                return trade_value * Decimal(str(pct))
        return Decimal(0)
