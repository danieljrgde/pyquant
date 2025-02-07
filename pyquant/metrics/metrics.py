from abc import ABC, abstractmethod
from decimal import Decimal

#------------------------------#
#--- BASE METRIC CLASS --------#
#------------------------------#

class Metric(ABC):
    
    def __init__(self):
        pass
    
    def __call__(self, *args, **kwargs):
        return self.calculate(*args, **kwargs)
    
    @abstractmethod
    def calculate(self, *args, **kwargs) -> Decimal:
        pass



#------------------------------#
#--- PERFORMANCE METRICS ------#
#------------------------------#

class CumulativeReturn(Metric):
    r"""
    A cumulative return on an investment is the aggregate
    amount that the investment has gained or lost over time,
    independent of the amount of time involved. The cumulative
    return is expressed as a percentage, and it is the raw
    mathematical return of the following calculation:
    
    .. math::
        \frac{Current Price - Original Price}{Original Price}
        
    See more https://www.investopedia.com/terms/c/cumulativereturn.asp
    """
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class AnnualReturn(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class MonthlyReturn(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class DailyReturn(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class SharpeRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class SortinoRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class OmegaRatio(Metric):
    def calculate(self, *args, **kwargs) -> Decimal:
        return Decimal(0)


class CalmarRatio(Metric):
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
