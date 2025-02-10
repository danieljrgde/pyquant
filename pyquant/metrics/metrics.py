from typing import List, Union

import polars as pl

from pyquant.trade import Trade

#------------------------------#
#--- PERFORMANCE METRICS ------#
#------------------------------#

def returns(values: pl.Series) -> pl.DataFrame:
    return values.pct_change()


def cumulative_return():
    pass


def period_returns(returns: pl.DataFrame, period: str):
    pass


def sharpe_ratio(returns: pl.Series, risk_free_rate: Union[float, pl.Series]) -> float:
    pass


def sortino_ratio():
    pass


def omega_ratio():
    pass


def calmar_ratio():
    pass


def best_day():
    pass


def worst_day():
    pass


def best_month():
    pass


def worst_month():
    pass


def best_year():
    pass


def worst_year():
    pass



#------------------------------#
#--- RISK METRICS -------------#
#------------------------------#

def annualized_volatility():
    pass


def max_drawdown():
    pass


def longest_drawdown():
    pass


def cvar():
    pass


def risk_of_ruin():
    pass


def kelly_criterion():
    pass


def recovery_factor():
    pass


def ulcer_index():
    pass


def serenity_ratio():
    pass


def skewness():
    pass


def kurtosis():
    pass


def realized_pnl():
    pass


def unrealized_pnl():
    pass



#------------------------------#
#--- COMPARISON METRICS -------#
#------------------------------#

def alpha():
    pass


def beta():
    pass


def correlation():
    pass


def information_ratio():
    pass


def treynor_ratio():
    pass


def modigliani_ratio():
    pass


def tracking_error():
    pass


def jensen_alpha():
    pass