class Order:
    
    def __init__(self, ticker, size, side, limit_price, stop_price, sl_price, tp_price):
        
        self.ticker = ticker
        self.size = size
        self.side = side
        self.limit_price = limit_price
        self.stop_price = stop_price
        self.sl_price = sl_price
        self.tp_price = tp_price
        
        self.status = "open"
                        
        
    #------------------------------#
    #--- PROPERTIES ---------------#
    #------------------------------#
    
    @property
    def is_contingent(self):
        return self.order_type in ('limit', 'stop')
    
    @property
    def is_long(self):
        return self.side == "buy"
    
    @property
    def is_short(self):
        return self.side == "sell"
    
    
    #------------------------------#
    #--- SETTERS ------------------#
    #------------------------------#
    
    def set_status(self, status):
        self.status = status