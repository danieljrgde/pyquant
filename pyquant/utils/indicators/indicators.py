from typing import List

import polars as pl

# https://www.incrediblecharts.com/indicators/technical-indicators.php
#https://github.com/nardew/talipp

#------------------------------#
#--- MOVING AVERAGES ----------#
#------------------------------#

def moving_average(period: int, col: str = "close", suffix: str = "ma") -> pl.Expr:  
    """Calculate the moving average of a specified column over a given window size.

    Args:
        period (int): The window size for the moving average.
        col (str, optional): The name of the column to calculate the moving average on. Defaults to "close".
        suffix (str, optional): The suffix to append to the resulting column name. Defaults to "ma".

    Returns:
        pl.Expr: An expression representing the moving average of the specified column.
    """
    return pl.col(col).rolling_mean(window_size=period).alias(f"{col}_{suffix}")


def exponential_moving_averages(period: int, col: str = "close", suffix: str = "ema") -> pl.Expr:
    """Calculate the exponential moving average of a specified column over a given window size.

    Args:
        period (int): The window size for the moving average.
        col (str, optional): The name of the column to calculate the moving average on. Defaults to "close".
        suffix (str, optional): The suffix to append to the resulting column name. Defaults to "ema".

    Returns:
        pl.Expr: An expression representing the exponential moving average of the specified column.
    """
    return pl.col(col).ewm_mean(span=period).alias(f"{col}_{suffix}")



#------------------------------#
#--- BOLLINGER BANDS ----------#
#------------------------------#

def bollinger_bands(period: int, col: str = "close", suffix: str = "bb") -> List[pl.Expr]:        
    """Calculate Bollinger Bands for a given column in a DataFrame.
    Bollinger Bands are a type of statistical chart characterizing the prices and volatility over time of a financial instrument or commodity, using a formulaic method propounded by John Bollinger in the 1980s.

    Args:
        period (int): The number of periods to use for the rolling calculation.
        col (str, optional): The name of the column to calculate the Bollinger Bands on. Defaults to "close".
        suffix (str, optional): The suffix to append to the resulting column names. Defaults to "bb".

    Returns:
        list: A list containing three elements:
            - upper_band (Expr): The upper Bollinger Band.
            - middle_band (Expr): The middle Bollinger Band (rolling mean).
            - lower_band (Expr): The lower Bollinger Band.
    """
    rolling_mean = pl.col(col).rolling_mean(window_size=period)
    rolling_std = pl.col(col).rolling_std(window_size=period)
    upper_band = (rolling_mean + 2 * rolling_std).alias(f"{col}_{suffix}_upper")
    middle_band = rolling_mean.alias(f"{col}_{suffix}_middle")
    lower_band = (rolling_mean - 2 * rolling_std).alias(f"{col}_{suffix}_lower")
    return [upper_band, middle_band, lower_band]



#------------------------------#
#--- STRENGTH -----------------#
#------------------------------#

def relative_strength_index(period: int, col: str = "close", suffix: str = "rsi") -> List[pl.Expr]:
    pass


#------------------------------#
#--- MASS ---------------------#
#------------------------------#


#------------------------------#
#--- MOMENTUM -----------------#
#------------------------------#