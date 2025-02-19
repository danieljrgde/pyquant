import math
from typing import List

import polars as pl

from .metric import Metric

#------------------------------#
#--- ABSOLUTE RETURN ----------#
#------------------------------#

class PortfolioValue(Metric):
    
    @property
    def name(self) -> str:
        return "Portfolio Value"
    
    def expr(self, symbols: List[str]) -> pl.Expr:
        return pl.col("cash") + pl.sum_horizontal(pl.col(f"{symbol}_close") * pl.col(f"{symbol}_quantity") for symbol in symbols)

    
class PortfolioReturns(Metric):
    
    @property
    def name(self) -> str:
        return "Portfolio portfolio_Returns"
    
    def expr(self, symbols: List[str]) -> pl.Expr:
        return (pl.col("cash") + pl.sum_horizontal(pl.col(f"{symbol}_close") * pl.col(f"{symbol}_quantity") for symbol in symbols)).pct_change()


class TotalReturn(Metric):
    
    @property
    def name(self) -> str:
        return "Total Return"
    
    def expr(self, portfolio_value: pl.Expr) -> pl.Expr:
        return ( portfolio_value - portfolio_value.first() ) / portfolio_value.first()
    

class AnnualizedReturn(Metric):
    
    @property
    def name(self) -> str:
        return "Annualized Return"
    
    def expr(self, portfolio_value: pl.Expr, date: pl.Expr) -> pl.Expr:
        years = (date - date.first()).dt.total_days() / 365.25
        total_return = (portfolio_value - portfolio_value.first()) / portfolio_value.first()
        return ((1 + total_return) ** (1 / years)) - 1
    
    
class CAGR(Metric):
    
    @property
    def name(self) -> str:
        return "Compound Growth Rate (CAGR)"
    
    def expr(self, portfolio_value: pl.Expr, date: pl.Expr) -> pl.Expr:
        years = (date - date.first()).dt.total_days() / 365.25
        return ((portfolio_value / portfolio_value.first()) ** (1 / years)) - 1
    

class RealizedPnL(Metric):
    
    @property
    def name(self) -> str:
        return "Realized PnL"
    
    def expr(self, symbols: List[str]) -> pl.Expr:
        daily_pnl = pl.sum_horizontal(
            pl.col(f"{symbol}_exit_price") * pl.col(f"{symbol}_exit_quantity")
            - pl.col(f"{symbol}_entry_price") * pl.col(f"{symbol}_entry_quantity")
            - pl.col(f"{symbol}_total_commissions")
            for symbol in symbols
        )
        return daily_pnl.cum_sum()   ## THIS IS WRONGGG
    
    
class UnrealizedPnL(Metric):
    
    @property
    def name(self) -> str:
        return "Unrealized PnL"
    
    def expr(self, symbols: List[str]) -> pl.Expr:
        pass
    
    

#------------------------------#
#--- RELATIVE PERFORMANCE -----#
#------------------------------#
    
class ReturnOnCapital(Metric):
    
    @property
    def name(self) -> str:
        return "Return on Capital"
    
    def expr(self, portfolio_value: pl.Expr) -> pl.Expr:
        return (portfolio_value - portfolio_value.first()) / portfolio_value.first()
    
    
class ReturnOnRisk(Metric):
    
    @property
    def name(self) -> str:
        return "Return on Risk"
    
    def expr(self) -> pl.Expr:
        pass
    

class Autocorrelation(Metric):
    
    @property
    def name(self) -> str:
        return "Autocorrelation"
    
    def expr(self, portfolio_returns: pl.Expr) -> pl.Expr:
        return pl.corr(portfolio_returns, portfolio_returns.shift(-1))
    

class BestDay(Metric):
    
    @property
    def name(self) -> str:
        return "Best Day"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_max(window_size=1, by=date.dt.date())


class WorstDay(Metric):
    
    @property
    def name(self) -> str:
        return "Worst Day"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_min(window_size=1, by=date.dt.date())


class BestMonth(Metric):
    
    @property
    def name(self) -> str:
        return "Best Month"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_max(window_size=1, by=date.dt.truncate("1mo"))


class WorstMonth(Metric):
    
    @property
    def name(self) -> str:
        return "Worst Month"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_min(window_size=1, by=date.dt.truncate("1mo"))


class BestYear(Metric):
    
    @property
    def name(self) -> str:
        return "Best Year"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_max(window_size=1, by=date.dt.truncate("1y"))


class WorstYear(Metric):
    
    @property
    def name(self) -> str:
        return "Worst Year"
    
    def expr(self, portfolio_returns: pl.Expr, date: pl.Expr) -> pl.Expr:
        return portfolio_returns.rolling_min(window_size=1, by=date.dt.truncate("1y"))
    
    

#------------------------------#
#--- EFFICIENCY RATIOS --------#
#------------------------------#
    

class SharpeRatio(Metric):
    
    annualization_factor = {
        "1m": math.sqrt(60 * 24 * 252),         # 1 minute
        "2m": math.sqrt(60 * 24 * 252 / 2),     # 2 minutes
        "5m": math.sqrt(60 * 24 * 252 / 5),     # 5 minutes
        "15m": math.sqrt(60 * 24 * 252 / 15),   # 15 minutes
        "30m": math.sqrt(60 * 24 * 252 / 30),   # 30 minutes
        "60m": math.sqrt(24 * 252),             # 1 hour
        "1h": math.sqrt(24 * 252),              # 1 hour
        "1d": math.sqrt(252),                   # 1 day
        "5d": math.sqrt(252 / 5),               # 5 days
        "1wk": math.sqrt(52),                   # 1 week
        "1mo": math.sqrt(12),                   # 1 month
        "3mo": math.sqrt(4),                    # 3 months
    }
    
    @property
    def name(self) -> str:
        return "Sharpe Ratio (Annualized)"
    
    def expr(self, portfolio_returns: pl.Expr, risk_free_rate: pl.Expr | float = 0.0, interval="1d") -> pl.Expr:
        excess_returns = portfolio_returns - risk_free_rate
        cumulative_mean = excess_returns.cum_sum() / excess_returns.cum_count()
        cumulative_std = (((excess_returns - cumulative_mean) ** 2).cum_sum() / excess_returns.cum_count() ).sqrt()
        sharpe_ratio = (cumulative_mean / cumulative_std) * self.annualization_factor.get(interval, math.sqrt(252))
        return sharpe_ratio
    

class SortinoRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Sortino Ratio"
    
    def expr(self) -> pl.Expr:
        pass


class CalmarRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Calmar Ratio"
    
    def expr(self) -> pl.Expr:
        pass
    

class SerenityRatio(Metric):
    
    @property
    def name(self) -> str:
        return "Serenity Ratio"
    
    def expr(self) -> pl.Expr:
        pass
    
    
class ProfitFactor(Metric):
    
    @property
    def name(self) -> str:
        return "Profit Factor"
    
    def expr(self) -> pl.Expr:
        pass