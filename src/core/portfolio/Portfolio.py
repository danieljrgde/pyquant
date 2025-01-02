import polars as pl


class Portfolio:
    
    def __init__(self, initial_cash: float, initial_assets={}):
        
        #
        self.initial_cash = initial_cash
        self.initial_assets = initial_assets

        #
        self.cash = initial_cash
        self.history = []
        
    
    #------------------------------#
    #--- METHODS ------------------#
    #------------------------------#
    
    def rebalance(self):
        pass
    
    
    def get_position(ticker: str) -> int:
        pass
    
    
    #------------------------------#
    #--- METRICS ------------------#
    #------------------------------#
    
    
    
    #------------------------------#
    #--- PLOT ---------------------#
    #------------------------------#
    
    