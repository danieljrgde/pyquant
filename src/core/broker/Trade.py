class Trade:
    
    def __init__(self, ticker, side, size, price):
        self.ticker = ticker
        self.side = side
        self.price = price
        self.size = size
        
    def __repr__(self):
        return f'<Trade: {self.ticker} {self.size}@{self.price}>'