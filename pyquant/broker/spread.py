from abc import ABC, abstractmethod
from typing import Dict, Tuple

#------------------------------#
#--- BASE SPREAD --------------#
#------------------------------#

class Spread(ABC):

    @abstractmethod
    def get_bid_ask(self, symbol: str, ohlcv: Dict) -> Tuple[float, float]:
        """Returns bid and ask prices."""
        pass



#------------------------------#
#--- NO SPREAD ----------------#
#------------------------------#

class NoSpread(Spread):
    """Applies a fixed bid-ask spread percentage."""

    def get_bid_ask(self, symbol: str, ohlcv: Dict) -> Tuple[float, float]:
        close_price = ohlcv[f"{symbol}_close"]
        return close_price, close_price
    
    

#------------------------------#
#--- FIXED SPREAD -------------#
#------------------------------#

class FixedSpread(Spread):
    """Applies a fixed bid-ask spread percentage."""

    def __init__(self, spread_pct: float = 0.001):
        self.spread_pct = spread_pct

    def get_bid_ask(self, symbol: str, ohlcv: Dict) -> Tuple[float, float]:
        mid_price = ( ohlcv[f"{symbol}_high"] + ohlcv[f"{symbol}_low"] ) / 2
        bid_price = mid_price * (1 - self.spread_pct / 2)
        ask_price = mid_price * (1 + self.spread_pct / 2)
        return bid_price, ask_price



#------------------------------#
#--- VOLATILITY SPREAD --------#
#------------------------------#

class VolatilitySpread(Spread):
    """Spread widens when price volatility increases."""

    def __init__(self, base_spread_pct: float = 0.0005, volatility_factor: float = 0.005):
        self.base_spread_pct = base_spread_pct
        self.volatility_factor = volatility_factor

    def get_bid_ask(self, symbol: str, ohlcv: Dict) -> Tuple[float, float]:
        volatility = abs(ohlcv[f"{symbol}_high"] - ohlcv[f"{symbol}_low"]) / ohlcv[f"{symbol}_low"]
        spread_pct = self.base_spread_pct + (volatility * self.volatility_factor)

        mid_price = (ohlcv[f"{symbol}_high"] + ohlcv[f"{symbol}_low"]) / 2
        bid_price = mid_price * (1 - spread_pct / 2)
        ask_price = mid_price * (1 + spread_pct / 2)
        return bid_price, ask_price
