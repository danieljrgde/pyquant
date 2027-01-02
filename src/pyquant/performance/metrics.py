"""How a strategy did, calculated from its equity, its returns or its closed trades.

Equity and returns have one value per period, usually a day. `periods_per_year` turns
results per period into yearly ones.
"""

import math

import numpy as np
import pandas as pd

# Loaded on first use: scipy comes with the `stats` extra
lazy from scipy.stats import t as t_distribution

TRADING_DAYS_PER_YEAR = 252  # of stock markets


def to_daily(equity: pd.Series) -> pd.Series:
	"""Keep the last value of each day, so that yearly ratios also work for intraday data.

	If the first day has several points, its first one is kept too, dated a day
	earlier. Without it, the return of the first day would be lost.

	Args:
		equity: Values indexed by date and time.

	Returns:
		One value per day, without time zone.

	Raises:
		TypeError: If the values aren't indexed by date.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> times = pd.to_datetime(["2024-01-02 16:00", "2024-01-03 10:00", "2024-01-03 16:00"])
		>>> list(metrics.to_daily(pd.Series([100, 103, 102], index=times)))
		[100, 102]
	"""
	if not isinstance(equity.index, pd.DatetimeIndex):
		raise TypeError(f"Expected values with a DatetimeIndex, got {type(equity.index).__name__}.")
	equity = equity.sort_index()
	days = pd.DatetimeIndex(equity.index).normalize().tz_localize(None)
	daily: pd.Series = equity.groupby(days).last()
	if len(days) > 1 and days[0] == days[1]:
		start = equity.iloc[:1].set_axis(days[:1].shift(-1, freq="D"))
		with_start: pd.Series = pd.concat([start, daily])
		return with_start
	return daily


def to_returns(equity: pd.Series) -> pd.Series:
	"""Turn values into the gain or loss of each period, as a fraction of the one before.

	Once nothing is left, or you owe money, there is nothing to compare with. So periods that
	start at 0 or below are left out.

	Args:
		equity: The equity or prices, oldest first.

	Returns:
		One value per period, so one less than there are values.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 11_000, 9_900])
		>>> [round(value, 2) for value in metrics.to_returns(equity)]
		[0.1, -0.1]
	"""
	returns: pd.Series = equity.pct_change()[equity.shift() > 0]
	return returns.dropna()


# --- RETURN AND RISK ---


def total_return(equity: pd.Series) -> float:
	r"""Gain or loss from the first to the last value.

	The simplest measure: 0.08 means that 100 became 108. It doesn't say how long that took,
	or how rough the way was.

	.. math::

		\text{total return} = \frac{E_\text{last}}{E_\text{first}} - 1

	:math:`E` is the equity.

	Args:
		equity: The equity, oldest first.

	Returns:
		A fraction, so 0.12 is a gain of 12%.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 11_000, 9_900, 10_800])
		>>> round(metrics.total_return(equity), 4)
		0.08
	"""
	return float(equity.iloc[-1] / equity.iloc[0] - 1)


def cagr(equity: pd.Series, *, periods_per_year: int) -> float:
	r"""Compound annual growth rate: the steady yearly growth with the same end result.

	It makes backtests of different lengths comparable. Be careful with short ones: a good
	month becomes an incredible year.

	.. math::

		\text{CAGR} = \left(\frac{E_\text{last}}{E_\text{first}}\right)^{P / n} - 1

	:math:`E` is the equity, :math:`n` the number of periods between the first and the last
	value, and :math:`P` the number of periods per year.

	Args:
		equity: The equity, oldest first.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		A fraction per year. 0 with a single value, and -1 if nothing is left.

	Example:
		From 10,000 to 12,100 in two years is 10% per year:

		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 10_500, 12_100])
		>>> round(metrics.cagr(equity, periods_per_year=1), 4)
		0.1
	"""
	periods = len(equity) - 1  # n equity points span n - 1 periods
	if periods <= 0:
		return 0.0
	growth = equity.iloc[-1] / equity.iloc[0]
	return float(growth ** (periods_per_year / periods) - 1) if growth > 0 else -1.0


def volatility(returns: pd.Series, *, periods_per_year: int) -> float:
	r"""How much returns vary around their average, per year.

	The most common measure of risk. A broad stock index has about 0.15 to 0.20, and a single
	stock often 0.30 or more. It counts good surprises as much as bad ones.

	.. math::

		\text{volatility} = \sqrt{P} \times
		\sqrt{\frac{1}{n - 1} \sum_{i=1}^{n} (r_i - \bar{r})^2}

	:math:`r_i` is the return of a period, :math:`\bar{r}` their average, :math:`n` their
	number, and :math:`P` the number of periods per year.

	Args:
		returns: The return of each period, as fractions.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		A fraction per year, so 0.2 is 20%.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> round(metrics.volatility(returns, periods_per_year=252), 4)
		0.1372
	"""
	return float(returns.std() * np.sqrt(periods_per_year))


def drawdown(equity: pd.Series) -> pd.Series:
	r"""How far the equity is below its highest value so far, at each moment.

	It shows what it felt like to hold on: how deep the losses were, and how long it took to
	get back.

	.. math::

		D_t = \frac{E_t - M_t}{M_t}
		\qquad
		M_t = \max_{s \le t} E_s

	:math:`E_t` is the equity at a moment, and :math:`M_t` its highest value until then.

	Args:
		equity: The equity, oldest first.

	Returns:
		One value per moment, 0 at a new high, and -0.1 if it's 10% below the last one.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 11_000, 9_900, 10_800])
		>>> [round(value, 4) for value in metrics.drawdown(equity)]
		[0.0, 0.0, -0.1, -0.0182]
	"""
	peak = equity.cummax()
	decline: pd.Series = (equity - peak) / peak
	return decline


def max_drawdown(equity: pd.Series) -> float:
	r"""The worst fall from a peak to the lowest point after it.

	It answers how much you could have lost with the worst timing. Expect more than that in
	the future: a longer history can only make it worse.

	.. math::

		\text{max drawdown} = \min_t \frac{E_t - M_t}{M_t}

	:math:`E_t` is the equity at a moment, and :math:`M_t` its highest value until then.

	Args:
		equity: The equity, oldest first.

	Returns:
		A fraction that is never above 0. -0.2 is a fall of 20%.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 11_000, 9_900, 10_800])
		>>> round(metrics.max_drawdown(equity), 4)
		-0.1
	"""
	return float(drawdown(equity).min())


# --- RATIOS ---


def sharpe_ratio(returns: pd.Series, *, risk_free_rate: float, periods_per_year: int) -> float:
	r"""Yearly return above the risk-free rate, per unit of volatility.

	The most used number to compare strategies, because it puts the gain in relation to the
	risk. Around 0.5 is typical of stocks, and 1 is good. If a backtest shows more than 2 over
	many years, look for a mistake first.

	.. math::

		\text{Sharpe} = \sqrt{P} \times \frac{\bar{x}}{\sigma_x}
		\qquad
		x_i = r_i - \frac{r_f}{P}

	:math:`r_i` is the return of a period, :math:`r_f` the yearly risk-free rate, :math:`P` the
	number of periods per year, and :math:`\sigma_x` the standard deviation of :math:`x`.

	Args:
		returns: The return of each period, as fractions.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		The ratio. Infinite if there was a gain without any risk, and 0 without either.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> round(metrics.sharpe_ratio(returns, risk_free_rate=0.03, periods_per_year=252), 2)
		3.09
	"""
	excess = returns - risk_free_rate / periods_per_year
	return _ratio(np.sqrt(periods_per_year) * excess.mean(), excess.std())


def sortino_ratio(returns: pd.Series, *, risk_free_rate: float, periods_per_year: int) -> float:
	r"""Like the Sharpe ratio, but only bad periods count as risk.

	A strategy with a few large gains looks risky to the Sharpe ratio. Here, large gains
	don't count against it. If this is much higher than the Sharpe ratio, most surprises were
	good ones.

	.. math::

		\text{Sortino} = \sqrt{P} \times
		\frac{\bar{x}}{\sqrt{\frac{1}{n} \sum_{i=1}^{n} \min(x_i, 0)^2}}
		\qquad
		x_i = r_i - \frac{r_f}{P}

	:math:`r_i` is the return of a period, :math:`r_f` the yearly risk-free rate, :math:`n` the
	number of periods, and :math:`P` how many of them a year has.

	Args:
		returns: The return of each period, as fractions.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		The ratio. Infinite if there was a gain and no period below the risk-free rate.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> round(metrics.sortino_ratio(returns, risk_free_rate=0.03, periods_per_year=252), 2)
		5.71
	"""
	excess = returns - risk_free_rate / periods_per_year
	downside = np.sqrt((excess.clip(upper=0) ** 2).mean())
	return _ratio(np.sqrt(periods_per_year) * excess.mean(), downside)


def calmar_ratio(yearly_growth: float, worst_drawdown: float) -> float:
	r"""Yearly growth per unit of the worst drawdown.

	With 1, a year of growth makes up for the worst loss. It rests on a single event, the
	worst fall, so it changes a lot from one backtest to another.

	.. math::

		\text{Calmar} = \frac{\text{CAGR}}{|\text{max drawdown}|}

	Args:
		yearly_growth: The result of `cagr()`.
		worst_drawdown: The result of `max_drawdown()`.

	Returns:
		The ratio. Infinite if it grew without any drawdown.

	Example:
		>>> from pyquant.performance import metrics
		>>> metrics.calmar_ratio(yearly_growth=0.12, worst_drawdown=-0.24)
		0.5
	"""
	return _ratio(yearly_growth, abs(worst_drawdown))


def _ratio(gain: float, risk: float) -> float:
	"""Divide a gain by its risk. Without any risk, a gain is infinitely good, and no gain is 0."""
	if risk == 0:
		return math.copysign(math.inf, gain) if gain else 0.0
	return float(gain / risk)


# --- SIGNIFICANCE ---


def sharpe_tstat(returns: pd.Series, *, risk_free_rate: float, periods_per_year: int) -> float:
	r"""How sure you can be that the Sharpe ratio is above 0.

	A high Sharpe ratio over a few weeks says little. This counts the length too: above 2, it
	is rarely luck. That only holds for the first idea you test. If you try 20 versions, one
	of them gets there by chance.

	.. math::

		t = \text{Sharpe} \times \sqrt{\text{years}}
		\qquad
		\text{years} = \frac{n}{P}

	:math:`n` is the number of returns, and :math:`P` the number of periods per year.

	Args:
		returns: The return of each period, as fractions.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		How many standard errors the ratio is above 0.

	Example:
		>>> import numpy as np
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series(np.random.default_rng(1).normal(0.0005, 0.01, size=1000))
		>>> round(metrics.sharpe_tstat(returns, risk_free_rate=0.0, periods_per_year=252), 2)
		-0.14
	"""
	years = len(returns) / periods_per_year
	return math.sqrt(years) * sharpe_ratio(
		returns, risk_free_rate=risk_free_rate, periods_per_year=periods_per_year
	)


def sharpe_pvalue(returns: pd.Series, *, risk_free_rate: float, periods_per_year: int) -> float:
	r"""The chance of a Sharpe ratio at least this high by pure luck.

	Below 0.05 is usually called significant. The same warning as for `sharpe_tstat()` applies:
	it's only true for the first idea you test. Needs the `stats` extra.

	.. math::

		p = P(T_{n-1} \ge t)

	:math:`t` is the result of `sharpe_tstat()`, :math:`n` the number of returns, and
	:math:`T_{n-1}` follows Student's t-distribution with :math:`n - 1` degrees of freedom.

	Args:
		returns: The return of each period, as fractions.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		A probability from 0 to 1. Lower is better.

	Raises:
		ImportError: If scipy isn't installed.

	Example:
		>>> import numpy as np
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series(np.random.default_rng(1).normal(0.0005, 0.01, size=1000))
		>>> round(metrics.sharpe_pvalue(returns, risk_free_rate=0.0, periods_per_year=252), 3)
		0.554
	"""
	tstat = sharpe_tstat(returns, risk_free_rate=risk_free_rate, periods_per_year=periods_per_year)
	try:
		return float(t_distribution.sf(tstat, df=len(returns) - 1))
	except ImportError as error:
		raise ImportError("scipy is required for p-values: pip install scipy") from error


# --- AGAINST A BENCHMARK ---


def active_returns(returns: pd.Series, benchmark_returns: pd.Series) -> pd.Series:
	r"""How much better than the benchmark each period was.

	`tracking_error()` and `information_ratio()` build on it.

	.. math::

		a_i = r_i - b_i

	:math:`r_i` is the return of the strategy in a period, and :math:`b_i` that of the
	benchmark.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.

	Returns:
		One value per period, negative if the benchmark did better.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> [round(value, 4) for value in metrics.active_returns(returns, benchmark)]
		[0.003, 0.001, 0.003, -0.002, -0.001]
	"""
	returns, benchmark_returns = returns.align(benchmark_returns, join="inner")
	active: pd.Series = returns - benchmark_returns
	return active


def beta(returns: pd.Series, benchmark_returns: pd.Series) -> float:
	r"""How much the strategy moves when the benchmark moves by 1%.

	With 1, it moves like the benchmark, and with 0.5 half as much. Near 0, it doesn't depend
	on it. Below 0, it tends to rise when the benchmark falls.

	.. math::

		\beta = \frac{\operatorname{cov}(r, b)}{\operatorname{var}(b)}

	:math:`r` are the returns of the strategy, and :math:`b` those of the benchmark.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.

	Returns:
		The factor, or 0 if the benchmark never moved.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> round(metrics.beta(returns, benchmark), 2)
		1.19
	"""
	returns, benchmark_returns = returns.align(benchmark_returns, join="inner")
	variance = benchmark_returns.var()
	return float(returns.cov(benchmark_returns) / variance) if variance else 0.0


def alpha(
	returns: pd.Series,
	benchmark_returns: pd.Series,
	*,
	risk_free_rate: float,
	periods_per_year: int,
) -> float:
	r"""Yearly return above what beta explains, called Jensen's alpha.

	You can get a beta of 1 by just buying an index fund. Alpha is what the strategy added to
	that. Above 0, it earned more than its market risk alone would have.

	.. math::

		\alpha = (P\,\bar{r} - r_f) - \beta \, (P\,\bar{b} - r_f)

	:math:`\bar{r}` is the average return of the strategy per period, :math:`\bar{b}` that of
	the benchmark, :math:`r_f` the yearly risk-free rate, and :math:`P` the number of periods
	per year.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		A fraction per year, so 0.03 is 3% per year.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> alpha = metrics.alpha(returns, benchmark, risk_free_rate=0.03, periods_per_year=252)
		>>> round(alpha, 3)
		0.16
	"""
	sensitivity = beta(returns, benchmark_returns)
	returns, benchmark_returns = returns.align(benchmark_returns, join="inner")
	excess = returns.mean() * periods_per_year - risk_free_rate
	benchmark_excess = benchmark_returns.mean() * periods_per_year - risk_free_rate
	return float(excess - sensitivity * benchmark_excess)


def tracking_error(
	returns: pd.Series, benchmark_returns: pd.Series, *, periods_per_year: int
) -> float:
	r"""How far the strategy strays from the benchmark, per year.

	An index fund is close to 0. An active strategy often has 0.05 or more.

	.. math::

		\text{tracking error} = \sqrt{P} \times \sigma_a
		\qquad
		a_i = r_i - b_i

	:math:`r_i` is the return of the strategy, :math:`b_i` that of the benchmark,
	:math:`\sigma_a` the standard deviation of the difference, and :math:`P` the number of
	periods per year.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		A fraction per year, so 0.05 is 5%.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> round(metrics.tracking_error(returns, benchmark, periods_per_year=252), 4)
		0.0362
	"""
	active = active_returns(returns, benchmark_returns)
	return volatility(active, periods_per_year=periods_per_year)


def information_ratio(
	returns: pd.Series, benchmark_returns: pd.Series, *, periods_per_year: int
) -> float:
	r"""Yearly return above the benchmark, per unit of tracking error.

	Like the Sharpe ratio, but it compares with the benchmark instead of the risk-free rate.
	It shows how steadily the strategy was better. Above 0.5 is good.

	.. math::

		\text{information ratio} = \sqrt{P} \times \frac{\bar{a}}{\sigma_a}
		\qquad
		a_i = r_i - b_i

	:math:`r_i` is the return of the strategy, :math:`b_i` that of the benchmark,
	:math:`\sigma_a` the standard deviation of the difference, and :math:`P` the number of
	periods per year.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		The ratio. Negative if the benchmark did better.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> round(metrics.information_ratio(returns, benchmark, periods_per_year=252), 2)
		5.57
	"""
	active = active_returns(returns, benchmark_returns)
	return sharpe_ratio(active, risk_free_rate=0.0, periods_per_year=periods_per_year)


def correlation(returns: pd.Series, benchmark_returns: pd.Series) -> float:
	r"""How closely the strategy follows the benchmark, from -1 to 1.

	1 means always in the same direction, 0 no connection, and -1 always the opposite. It says
	nothing about how large the moves are: that is `beta()`.

	.. math::

		\rho = \frac{\operatorname{cov}(r, b)}{\sigma_r \, \sigma_b}

	:math:`r` are the returns of the strategy, :math:`b` those of the benchmark, and
	:math:`\sigma` their standard deviations.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.

	Returns:
		A number from -1 to 1. NaN if one of them never moved.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> round(metrics.correlation(returns, benchmark), 2)
		0.98
	"""
	returns, benchmark_returns = returns.align(benchmark_returns, join="inner")
	return float(returns.corr(benchmark_returns))


# --- ROLLING ---


def rolling_sharpe_ratio(
	returns: pd.Series, window: int, *, risk_free_rate: float, periods_per_year: int
) -> pd.Series:
	"""The Sharpe ratio of the last periods, at each moment.

	A strategy that stopped working shows up here, while the ratio of the whole backtest hides
	it. The formula is the one of `sharpe_ratio()`.

	Args:
		returns: The return of each period, as fractions.
		window: How many periods each value looks back.
		risk_free_rate: What you'd earn per year without risk. 0.03 is 3%.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		One value per period. Empty (NaN) until the first window is full.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> rolling = metrics.rolling_sharpe_ratio(
		...     returns, window=3, risk_free_rate=0.0, periods_per_year=252
		... )
		>>> [round(value, 2) for value in rolling]
		[nan, nan, 8.48, -4.45, 1.24]
	"""
	excess = (returns - risk_free_rate / periods_per_year).rolling(window)
	ratio: pd.Series = excess.mean() / excess.std() * np.sqrt(periods_per_year)
	return ratio


def rolling_volatility(returns: pd.Series, window: int, *, periods_per_year: int) -> pd.Series:
	"""The volatility of the last periods, at each moment.

	It shows calm and nervous times. The formula is the one of `volatility()`.

	Args:
		returns: The return of each period, as fractions.
		window: How many periods each value looks back.
		periods_per_year: 252 for daily returns of stocks, 365 for crypto, 12 for months.

	Returns:
		One value per period. Empty (NaN) until the first window is full.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> rolling = metrics.rolling_volatility(returns, window=3, periods_per_year=252)
		>>> [round(value, 3) for value in rolling]
		[nan, nan, 0.139, 0.132, 0.135]
	"""
	yearly: pd.Series = returns.rolling(window).std() * np.sqrt(periods_per_year)
	return yearly


def rolling_max_drawdown(equity: pd.Series, window: int) -> pd.Series:
	"""The worst fall within the last periods, at each moment.

	Only peaks inside the window count. The formula is the one of `max_drawdown()`.

	Args:
		equity: The equity, oldest first.
		window: How many periods each value looks back.

	Returns:
		One value per period. Empty (NaN) until the first window is full.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> equity = pd.Series([10_000, 11_000, 9_900, 10_800])
		>>> [round(value, 3) for value in metrics.rolling_max_drawdown(equity, window=2)]
		[nan, 0.0, -0.1, 0.0]
	"""
	worst: pd.Series = equity.rolling(window).apply(max_drawdown, raw=False)
	return worst


def rolling_beta(returns: pd.Series, benchmark_returns: pd.Series, window: int) -> pd.Series:
	"""The beta of the last periods, at each moment.

	It shows when the strategy depends on the benchmark. The formula is the one of `beta()`.

	Args:
		returns: The return of each period, as fractions.
		benchmark_returns: The same for the benchmark. Periods that only one of them has
			are left out.
		window: How many periods each value looks back.

	Returns:
		One value per period. Empty (NaN) until the first window is full.

	Example:
		>>> import pandas as pd
		>>> from pyquant.performance import metrics
		>>> returns = pd.Series([0.012, -0.005, 0.007, -0.009, 0.004])
		>>> benchmark = pd.Series([0.009, -0.006, 0.004, -0.007, 0.005])
		>>> [round(value, 2) for value in metrics.rolling_beta(returns, benchmark, window=3)]
		[nan, nan, 1.14, 1.35, 1.24]
	"""
	returns, benchmark_returns = returns.align(benchmark_returns, join="inner")
	covariance = returns.rolling(window).cov(benchmark_returns)
	betas: pd.Series = covariance / benchmark_returns.rolling(window).var()
	return betas


# --- TRADES ---


def win_rate(pnls: list[float]) -> float:
	r"""The share of closed trades that made money.

	A high share isn't enough. If you win 90% of the time but lose ten times as much on the
	rest, you lose money. Look at `profit_factor()` and `expectancy()` too.

	.. math::

		\text{win rate} = \frac{\text{trades with a profit}}{\text{all closed trades}}

	Args:
		pnls: The profit or loss of each closed trade.

	Returns:
		A fraction from 0 to 1. 0 if there are no trades.

	Example:
		>>> from pyquant.performance import metrics
		>>> metrics.win_rate([120, -50, 80, -40])
		0.5
	"""
	return sum(pnl > 0 for pnl in pnls) / len(pnls) if pnls else 0.0


def profit_factor(pnls: list[float]) -> float:
	r"""Money won per unit of money lost.

	Above 1, the trades made money together. With 1.5, they won 1.50 for each 1.00 they lost.

	.. math::

		\text{profit factor} =
		\frac{\text{sum of all profits}}{|\text{sum of all losses}|}

	Args:
		pnls: The profit or loss of each closed trade.

	Returns:
		The ratio. Infinite if no trade lost money, and 0 if none made any.

	Example:
		>>> from pyquant.performance import metrics
		>>> round(metrics.profit_factor([120, -50, 80, -40]), 2)
		2.22
	"""
	won = sum(pnl for pnl in pnls if pnl > 0)
	lost = -sum(pnl for pnl in pnls if pnl < 0)
	return _ratio(won, lost)


def expectancy(pnls: list[float]) -> float:
	r"""The average profit or loss of a closed trade.

	What you can expect from the next trade, if the future is like the past. If it's small, a
	little more slippage or commission turns it into a loss.

	.. math::

		\text{expectancy} = \frac{1}{n} \sum_{i=1}^{n} \text{pnl}_i

	:math:`n` is the number of closed trades.

	Args:
		pnls: The profit or loss of each closed trade.

	Returns:
		An amount of money. 0 if there are no trades.

	Example:
		>>> from pyquant.performance import metrics
		>>> metrics.expectancy([120, -50, 80, -40])
		27.5
	"""
	return sum(pnls) / len(pnls) if pnls else 0.0
