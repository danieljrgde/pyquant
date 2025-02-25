import math
from abc import ABC, abstractmethod
from typing import List

import polars as pl

#------------------------------#
#--- BASE METRIC --------------#
#------------------------------#

class Metric(ABC):
    name: str = "Base Metric"
    short_description: str = "Abstract base class for evaluation metrics."
    long_description: str = __doc__

    @staticmethod
    @abstractmethod
    def expr(*args, **kwargs) -> pl.Expr:
        raise NotImplementedError("Method 'expr' must be implemented by subclass.")
    
    @staticmethod
    @abstractmethod
    def expr_rolling(*args, **kwargs) -> pl.Expr:
        raise NotImplementedError("Method 'expr_rolling' must be implemented by subclass.")
    
    @staticmethod
    @abstractmethod
    def expr_cumulative(*args, **kwargs) -> pl.Expr:
        raise NotImplementedError("Method 'expr_cumulative' must be implemented by subclass.")
    


#------------------------------#
#--- PORTFOLIO ----------------#
#------------------------------#

class PortfolioValue(Metric):
    name: str = "Portfolio Value"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        return pl.col("cash") + pl.sum_horizontal([pl.col(f"{symbol}_close") * pl.col(f"{symbol}_quantity") for symbol in symbols])

    
class PortfolioReturns(Metric):
    name: str = "Portfolio Returns"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        portfolio_value = PortfolioValue.expr(symbols)
        return portfolio_value.pct_change().fill_null(0)
    
    @staticmethod
    def expr_rolling(symbols: List[str], date: pl.Expr, widnow_size) -> pl.Expr:
        return PortfolioReturns.expr(symbols).rolling_mean_by(by=date, window_size=widnow_size)
    
    @staticmethod
    def expr_cumulative(symbols: List[str]) -> pl.Expr:
        portfolio_returns = PortfolioReturns.expr(symbols)
        return (1 + portfolio_returns).cum_prod() - 1
    


#------------------------------#
#--- DRAWDOWN -----------------#
#------------------------------#

class UncompoundedDrawdown(Metric):
    name: str = "Uncompounded Drowdown"
    short_description: str = "Drawdown of a returns series using uncompounded cumulative returns."
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        portfolio_returns = PortfolioReturns.expr(symbols)
        cumulative_portfolio_returns = portfolio_returns.cum_sum()
        previous_peaks = cumulative_portfolio_returns.cum_max()
        drawdown = cumulative_portfolio_returns - previous_peaks
        return drawdown
    

class CompoundedDrawdown(Metric):
    name: str = "Compounded Drowdown"
    short_description: str = "Drawdown of a returns series using compounded cumulative returns."
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        wealth_index = (1 + PortfolioReturns.expr(symbols)).cum_prod()
        previous_peaks = wealth_index.cum_max()
        drawdown = (wealth_index-previous_peaks) / previous_peaks
        return drawdown
    
    
class MaxCompoundedDrawdown(Metric):
    name: str = "Max Compounded Drowdown"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        drawdown = CompoundedDrawdown.expr(symbols)
        return drawdown.cum_min()
    

class MaxUncompoundedDrawdown(Metric):
    name: str = "Max Uncompounded Drowdown"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        drawdown = UncompoundedDrawdown.expr(symbols)
        return drawdown.cum_min()
    

# class LongestDrawdown(Metric):
#     name: str = "Longest Drowdown"
#     short_description: str = ""
#     long_description: str = __doc__
    
#     @staticmethod
#     def expr(symbols: List[str]) -> pl.Expr:
#         drawdown = Drawdown.expr(symbols)
#         is_in_drawdown = pl.when(drawdown < 0).then(1).otherwise(0)
#         drawdown_duration = is_in_drawdown.cum_sum() * is_in_drawdown
#         return drawdown_duration.cum_max()
    

# class AverageDrawdown(Metric):
#     name: str = "Longest Drowdown"
#     short_description: str = ""
#     long_description: str = __doc__
    
#     @staticmethod
#     def expr(symbols: List[str]) -> pl.Expr:
#         drawdown = Drawdown.expr(symbols)
#         drawdown_only = pl.when(drawdown < 0).then(drawdown).otherwise(None)
#         return drawdown_only.cum_sum() / drawdown_only.cum_count()
    


#------------------------------#
#--- SHARPE RATIO -------------#
#------------------------------#

class SharpeRatio(Metric):
    name: str = "Sharpe Ratio"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str], risk_free_rate: float | pl.Expr, interval) -> pl.Expr:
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
        portfolio_returns = PortfolioReturns.expr(symbols)
        excess_returns = portfolio_returns - risk_free_rate
        cumulative_count = excess_returns.cum_count()
        cumulative_mean = excess_returns.cum_sum() / cumulative_count
        cumulative_std = (((excess_returns - cumulative_mean) ** 2).cum_sum() / (cumulative_count-1) ).sqrt()
        sharpe_ratio = (cumulative_mean / cumulative_std) * annualization_factor.get(interval, math.sqrt(252))
        return sharpe_ratio
    
    
    
#------------------------------#
#--- COMMISSIONS --------------#
#------------------------------#    

class TotalCommissions(Metric):
    name: str = "Total Commissions"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        return pl.sum_horizontal([f"{symbol}_total_commissions" for symbol in symbols])
    
    @staticmethod
    def expr_rolling(symbols: List[str], date: pl.Expr, window_size) -> pl.Expr:
        total_commissions = TotalCommissions.expr(symbols)
        return total_commissions.rolling_sum_by(by=date, window_size=window_size)
    
    @staticmethod
    def expr_cumulative(symbols: List[str]) -> pl.Expr:
        total_commissions = TotalCommissions.expr(symbols)
        return total_commissions.cum_sum()
    
    

#------------------------------#
#--- DIVIDENDS ----------------#
#------------------------------#

class TotalDividends(Metric):
    name: str = "Total Dividends"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str]) -> pl.Expr:
        return pl.sum_horizontal([f"{symbol}_dividends_amount" for symbol in symbols])
    
    @staticmethod
    def expr_rolling(symbols: List[str], date: pl.Expr, window_size) -> pl.Expr:
        total_dividends = TotalDividends.expr(symbols)
        return total_dividends.rolling_sum_by(by=date, window_size=window_size)
    
    @staticmethod
    def expr_cumulative(symbols: List[str]) -> pl.Expr:
        total_dividends = TotalDividends.expr(symbols)
        return total_dividends.cum_sum()
    
    

#------------------------------#
#--- BENCHMARK COMPARISON -----#
#------------------------------#

class Beta(Metric):
    name: str = "Beta"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str], benchmark_close: pl.Expr) -> pl.Expr:
        benchmark_returns = benchmark_close.pct_change()
        portfolio_returns = PortfolioReturns.expr(symbols)
        # covariance = pl.rolling_cov(portfolio_returns, benchmark_returns, window_size=, min_samples=1)
    

class Alpha(Metric):
    name: str = "Alpha"
    short_description: str = ""
    long_description: str = __doc__
    
    @staticmethod
    def expr(symbols: List[str], benchmark_close: pl.Expr) -> pl.Expr:
        pass