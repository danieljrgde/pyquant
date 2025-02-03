from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, Tuple

#------------------------------#
#--- BASE SPREAD --------------#
#------------------------------#

class Spread(ABC):

    @abstractmethod
    def get_bid_ask(self, symbol: str, data_row: Dict) -> Tuple[Decimal, Decimal]:
        """Returns bid and ask prices."""
        pass



#------------------------------#
#--- FIXED SPREAD -------------#
#------------------------------#

class FixedSpread(Spread):
    """Applies a fixed bid-ask spread percentage."""

    def __init__(self, spread_pct: float = 0.001):
        self.spread_pct = Decimal(str(spread_pct))

    def get_bid_ask(self, symbol: str, data_row: Dict) -> Tuple[Decimal, Decimal]:
        mid_price = (Decimal(str(data_row[f"{symbol}_high"])) + Decimal(str(data_row[f"{symbol}_low"]))) / 2
        bid_price = mid_price * (1 - self.spread_pct / 2)
        ask_price = mid_price * (1 + self.spread_pct / 2)
        return bid_price, ask_price



#------------------------------#
#--- VOLATILITY SPREAD --------#
#------------------------------#

class VolatilitySpread(Spread):
    """Spread widens when price volatility increases."""

    def __init__(self, base_spread_pct: float = 0.0005, volatility_factor: float = 0.005):
        self.base_spread_pct = Decimal(str(base_spread_pct))
        self.volatility_factor = Decimal(str(volatility_factor))

    def get_bid_ask(self, symbol: str, data_row: Dict) -> Tuple[Decimal, Decimal]:
        volatility = abs(Decimal(str(data_row[f"{symbol}_high"])) - Decimal(str(data_row[f"{symbol}_low"]))) / Decimal(str(data_row[f"{symbol}_low"]))
        spread_pct = self.base_spread_pct + (volatility * self.volatility_factor)

        mid_price = (Decimal(str(data_row[f"{symbol}_high"])) + Decimal(str(data_row[f"{symbol}_low"]))) / 2
        bid_price = mid_price * (1 - spread_pct / 2)
        ask_price = mid_price * (1 + spread_pct / 2)
        return bid_price, ask_price
