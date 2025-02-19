from typing import Dict, List

import polars as pl

from pyquant.trade import Trade


class PortfolioHistory:
    
    def __init__(self):
        self._trades: List[Dict] = []
        self._dividends: List[Dict] = []
        self._stock_splits: List[Dict] = []
        self._snapshots: List[Dict] = []
    
    
    #------------------------------#
    #--- ADD RECORD ---------------#
    #------------------------------#
    
    def record_trade(self, trade: Trade):
        self._trades.append({
            "date": trade.date,
            "symbol": trade.symbol,
            "side": trade.side.value,
            "price": trade.price,
            "quantity": trade.quantity,
            "total_commissions": trade.total_commissions,
            "commissions": trade.commissions,
        })
    
    
    def record_dividend(self, date, symbol, amount_per_share, position, amount) -> None:
        self._dividends.append({
            "date": date,
            "symbol": symbol,
            "amount_per_share": amount_per_share,
            "position": position,
            "amount": amount,
        })
    
    
    def record_stock_split(self, date, symbol, amount_per_share, old_position, new_position) -> None:
        self._stock_splits.append({
            "date": date,
            "symbol": symbol,
            "amount_per_share": amount_per_share,
            "old_position": old_position,
            "new_position": new_position,
        })
    
    
    def record_snapshot(self, date, cash, holdings) -> None:
        self._snapshots.append({
            "date": date,
            "cash": cash,
            **{ f"{symbol}_quantity": quantity for symbol, quantity in holdings.items() },
        })
        
    
    
    #------------------------------#
    #--- CLEAR --------------------#
    #------------------------------#
    
    def clear(self) -> None:
        self._trades.clear()
        self._dividends.clear()
        self._stock_splits.clear()
        self._snapshots.clear()
