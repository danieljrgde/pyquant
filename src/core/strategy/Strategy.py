import polars as pl


class Strategy:    
    
    #------------------------------#
    #--- ABSTRACT METHODS ---------#
    #------------------------------#
    
    def set_indicators(self, df: pl.DataFrame) -> pl.DataFrame:
        raise NotImplementedError("This method should be implemented by Strategy subclasses.")
            
    
    def next(self, row):
        raise NotImplementedError("This method should be implemented by Strategy subclasses.")