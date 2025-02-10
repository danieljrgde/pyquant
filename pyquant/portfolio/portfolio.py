from datetime import datetime
from typing import Dict, List

from order import OrderSide
from trade import Trade


class Portfolio:
    
    def __init__(self, initial_cash: float, initial_holdings: Dict[str, float] = {}) -> None:
        
        # State
        self.cash: float = initial_cash
        self.holdings: Dict[str, float] = { k: v for k, v in initial_holdings.items() }
        
        # History
        self.trade_history: List[Trade] = []
        self.dividend_history: List[Dict] = []
        self.stock_split_history: List[Dict] = []
        
    
    
    #------------------------------#
    #--- UPDATE -------------------#
    #------------------------------#
        
    def update(self, trades: List[Trade]) -> None:        
        for trade in trades:
            if trade.side == OrderSide.BUY:
                self._handle_buy_trade(trade)
            elif trade.side == OrderSide.SELL:
                self._handle_sell_trade(trade)
            self.trade_history.append(trade)


    def _handle_buy_trade(self, trade: Trade) -> None:
        symbol = trade.symbol
        self.cash -= trade.quantity * trade.price + trade.total_commissions
        self.holdings[symbol] = self.get_holding(symbol) + trade.quantity
    
    
    def _handle_sell_trade(self, trade: Trade) -> None:        
        symbol = trade.symbol
        self.cash += trade.quantity * trade.price - trade.total_commissions
        self.holdings[symbol] = self.get_holding(symbol) - trade.quantity
        if self.holdings[symbol] == 0:
            del self.holdings[symbol]


    #------------------------------#
    #--- DIVIDEND & STOCK-SPLIT ---#
    #------------------------------#
    
    def collect_dividends(self, symbol: str, amount_per_share: float, date: datetime) -> None:
        position = self.get_holding(symbol)
        if position > 0:
            amount = position * amount_per_share
            self.cash += amount
            self.dividend_history.append({ "date": date, "symbol": symbol, "amount_per_share": amount_per_share, "position": position, "amount": amount })
    
    
    def handle_stock_split(self, symbol: str, split_ratio: float, date: datetime) -> None:
        position = self.get_holding(symbol)
        if position > 0:
            split_ratio = float(str(split_ratio))
            self.holdings[symbol] = position * split_ratio
            self.stock_split_history.append({ "date": date, "symbol": symbol, "split_ratio": split_ratio, "old_position": position, "new_position": self.holdings[symbol] })

    
    #------------------------------#
    #--- AUXILIARY ----------------#
    #------------------------------#
    
    def get_holding(self, symbol: str) -> float:
        return self.holdings.get(symbol, 0.0)
    
    
    