from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, List, Tuple

from core.order import Order, OrderSide, OrderType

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
    
    def __init__(self, buy_fixed: float, sell_fixed: float):
        self.buy_fixed = Decimal(str(buy_fixed))
        self.sell_fixed = Decimal(str(sell_fixed))
        

    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        if order.side == OrderSide.BUY:
            return self.buy_fixed
        else:  # SELL
            return self.sell_fixed
    


#------------------------------#
#--- PERCENTAGE COMMISSION ----#
#------------------------------#

class PercentageCommission(Commission):
    
    def __init__(self, buy_pct: float, sell_pct: float):
        self.buy_pct = Decimal(str(buy_pct))
        self.sell_pct = Decimal(str(sell_pct))
        

    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        if order.side == OrderSide.BUY:
            return execution_price * order.quantity * self.buy_pct
        else:  # SELL
            return execution_price * order.quantity * self.sell_pct
    


#------------------------------#
#--- MAKER TAKER COMMISSION ---#
#------------------------------#

class MakerTakerCommission(Commission):
    
    def __init__(self, maker_pct: float, taker_pct: float):
        self.maker_pct = Decimal(str(maker_pct))
        self.taker_pct = Decimal(str(taker_pct))
        

    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        pct = self.maker_pct if order.order_type == OrderType.LIMIT else self.taker_pct
        return pct * order.quantity * execution_price
    
    

#------------------------------#
#--- TIERED COMMISSION --------#
#------------------------------# 

class TieredCommission(Commission):
    
    def __init__(self, tiers: List[Tuple[float, float]]):
        self.tiers = sorted(tiers, key=lambda x: x[0])
    
    def calculate_commission(self, order: Order, execution_price: Decimal) -> Decimal:
        trade_value = order.quantity * execution_price
        for threshold, pct in reversed(self.tiers):
            if trade_value >= threshold:
                return trade_value * Decimal(str(pct))
        return Decimal(0)
