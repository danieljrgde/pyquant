from abc import ABC, abstractmethod
from decimal import Decimal
import polars as pl


#------------------------------#
#--- BASE METRIC CLASS --------#
#------------------------------#

class Metric(ABC):
    """
    Abstract base class for financial metrics.
    """
    
    @abstractmethod
    def calculate(self, *args, **kwargs) -> Decimal:
        """
        Calculates the metric value.
        """
        pass



#------------------------------#
#--- PERFORMANCE METRICS ------#
#------------------------------#

class CumulativeReturn(Metric):
    r"""
    A cumulative return on an investment is the aggregate amount that the investment has
    gained or lost over time, independent of the amount of time involved. The cumulative
    return is expressed as a percentage, and it is the raw mathematical return of the
    following calculation:
    
    .. math::
        
        
    Where:
        
        
    Learn more at `Investopedia <https://www.investopedia.com/terms/c/cumulativereturn.asp>`_.
    """
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class AnnualReturn(Metric):
    r"""
    An annual return is the return that an investment provides over time. It's expressed as a
    time-weighted annual percentage.
    
    .. math::
        CAGR = \left(\left(\frac{ending value}{beginning value}\right)^\frac{1}{years}\right) - 1
        
    Where:
        - :math: `CAGR` = compound annual growth rate
        - :math: `years` = holding period (in years)
        
    Learn more at `Investopedia <https://www.investopedia.com/terms/a/annual-return.asp>`_.
    """
    def calculate(self, dates: pl.Series, portfolio_values: pl.Series) -> Decimal:
        years = ( dates.max() - dates.min() ).days / 365.25   # Mean Gregorian year
        initial_value = portfolio_values[0]
        current_value = portfolio_values[-1]
        return ( current_value / initial_value ) ** ( 1/years )


class MonthlyReturn(Metric):
    def calculate(self, dates: pl.Series, portfolio_values: pl.Series) -> Decimal:
        years = ( dates.max() - dates.min() ).days / 365.25   # Mean Gregorian year
        initial_value = portfolio_values[0]
        current_value = portfolio_values[-1]
        return ( current_value / initial_value ) ** ( 1/years )
        return Decimal(0)


class DailyReturn(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class SharpeRatio(Metric):
    r"""
    A measure of an investment's risk-adjusted performance by comparing its return to that
    of a risk-free asset.
    
    .. math::
        \frac{R_p - R_f}{\sigma_p}
        
    Where:
        - :math: `R_p` = return of portfolio
        - :math: `R_f` = risk-free rate
        - :math: `\sigma_p` = standard deviation of the portfolio's excess return
    
    Learn more at `Investopedia <https://www.investopedia.com/terms/s/sharperatio.asp>`_.
    """
    def calculate(self, rp, rf, sigmap) -> Decimal:
        return Decimal(0)


class SortinoRatio(Metric):
    r"""
    Measures the risk-adjusted return of an investment, penalizing only downside risk.
    
    .. math::
        Sortino Ratio = \frac{R_p - r_f}{\sigma_d}
    
    Where:
        - :math:`R_p` = return of portfolio
        - :math:`r_f` = risk-free rate
        - :math:`\sigma_d` = downside deviation
        
    Learn more at `Investopedia <https://www.investopedia.com/terms/s/sortinoratio.asp>`_.
    """
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class OmegaRatio(Metric):
    r"""
    A ratio comparing the probability-weighted gains and losses of an investment.
    
    .. math::
        Omega Ratio = \frac{\int_{r_f}^{\infty} (1 - F(x))dx}{\int_{-\infty}^{r_f} F(x)dx}
    
    Where:
        - :math:`F(x)` = cumulative distribution function of returns
        - :math:`r_f` = risk-free rate
        
    Learn more at `Investopedia <https://www.investopedia.com/terms/s/sortinoratio.asp>`_.
    """
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class CalmarRatio(Metric):
    r"""
    A measure of risk-adjusted return using maximum drawdown as a risk metric.
    
    .. math::
        Calmar Ratio = \frac{Annualized Return}{Maximum Drawdown}
        
    Where:
        - :math:`F(x)` = cumulative distribution function of returns
        - :math:`r_f` = risk-free rate
        
    Learn more at `Investopedia <https://www.investopedia.com/terms/s/sortinoratio.asp>`_.
    """
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class BestDay(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class WorstDay(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class BestMonth(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class WorstMonth(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class BestYear(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class WorstYear(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)



#------------------------------#
#--- RISK METRICS -------------#
#------------------------------#

class AnnualizedVolatility(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class MaxDrawdown(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class LongestDrawdown(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class CVaR(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class RiskOfRuin(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class KellyCriterion(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class RecoveryFactor(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class UlcerIndex(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class SerenityRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class Skewness(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class Kurtosis(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)



#------------------------------#
#--- COMPARISON METRICS -------#
#------------------------------#

class Alpha(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class Beta(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class Correlation(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class InformationRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class TreynorRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class ModiglianiRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class TrackingError(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class JensenAlpha(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)
