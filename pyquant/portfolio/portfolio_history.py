from typing import Dict, List

import polars as pl
from trade import Trade


class PortfolioHistory:
    
    def __init__(self):
        self.trades: List[Trade] = []
        self.dividends: List[Dict] = []
        self.stock_splits: List[Dict] = []
        self.snapshots: List[Dict] = []
    
    
    #------------------------------#
    #--- ADD RECORD ---------------#
    #------------------------------#
    
    def record_trade(self, trade: Trade):
        self.trades.append(trade)
    
    
    def record_dividend(self, date, symbol, amount_per_share, position, amount) -> None:
        self.dividends.append({
            "date": date,
            "symbol": symbol,
            "amount_per_share": amount_per_share,
            "position": position,
            "amount": amount,
        })
    
    
    def record_stock_split(self, date, symbol, amount_per_share, old_position, new_position) -> None:
        self.stock_splits.append({
            "date": date,
            "symbol": symbol,
            "amount_per_share": amount_per_share,
            "old_position": old_position,
            "new_position": new_position,
        })
    
    
    def record_snapshot(self, date, cash, holdings) -> None:
        self.snapshots.append({
            "date": date,
            "cash": cash,
            **{ f"{symbol}_quantity": quantity for symbol, quantity in holdings.items() },
        })
    
    
    
    #------------------------------#
    #--- CLEAR --------------------#
    #------------------------------#
    
    def clear(self) -> None:
        self.trades.clear()
        self.dividends.clear()
        self.stock_splits.clear()
        self.snapshots.clear()
