class Backtest:
    
    def __init__(self, ):
        pass
    
    
    def run(self) -> None:
        pass
    
    
    #------------------------------#
    #--- VALIDATION ---------------#
    #------------------------------#
    
    def _validate_data(self) -> None:
        if len(symbols) == 0: raise ValueError("At least one symbol should be included in the strategy.")
        if data.is_empty(): raise ValueError("Input data cannot be empty.")
        if not set(data.columns).issuperset(set([f"{symbol}_{suffix}" for symbol in symbols for suffix in self.SYMBOL_COL_SUFFIXES])): raise ValueError(f"Each symbol should have their respective {''.join(self.SYMBOL_COL_SUFFIXES)} columns.")
        if "date" not in data.columns: raise ValueError("Data is missing the 'date' column.")