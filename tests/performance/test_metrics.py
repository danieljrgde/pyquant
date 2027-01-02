import math

import numpy as np
import pandas as pd
import pytest

from pyquant.performance.metrics import (
	alpha,
	beta,
	cagr,
	calmar_ratio,
	correlation,
	drawdown,
	expectancy,
	information_ratio,
	max_drawdown,
	profit_factor,
	rolling_beta,
	rolling_max_drawdown,
	rolling_sharpe_ratio,
	rolling_volatility,
	sharpe_pvalue,
	sharpe_ratio,
	sharpe_tstat,
	sortino_ratio,
	to_returns,
	total_return,
	tracking_error,
	volatility,
	win_rate,
)

WINDOW = 20


@pytest.fixture
def returns() -> pd.Series:
	return pd.Series(np.random.default_rng(0).normal(0.001, 0.01, size=600))


@pytest.fixture
def benchmark() -> pd.Series:
	return pd.Series(np.random.default_rng(1).normal(0.0, 0.01, size=600))


def test_returns_stop_once_nothing_is_left() -> None:
	equity = pd.Series([100.0, 110.0, -11.0, -22.0])
	# Going from -11 to -22 would otherwise count as a gain of 100%
	assert to_returns(equity).tolist() == pytest.approx([0.1, -1.1])


# --- RETURN AND RISK ---


@pytest.mark.parametrize(
	("equity", "expected"),
	[([100.0, 110.0, 121.0], 0.21), ([100.0, 100.0], 0.0), ([100.0, 80.0], -0.20)],
)
def test_total_return(equity, expected) -> None:
	assert total_return(pd.Series(equity)) == pytest.approx(expected)


@pytest.mark.parametrize(
	("equity", "expected"),
	[
		pytest.param([100.0, 105.0, 121.0], 0.10, id="two years"),
		pytest.param([100.0], 0.0, id="no time passed"),
		pytest.param([100.0, 0.0], -1.0, id="all is lost"),
		pytest.param([100.0, -50.0], -1.0, id="more than all is lost"),
	],
)
def test_cagr(equity, expected) -> None:
	assert cagr(pd.Series(equity), periods_per_year=1) == pytest.approx(expected)


def test_volatility_is_yearly() -> None:
	assert volatility(pd.Series([0.01, -0.01, 0.0]), periods_per_year=4) == pytest.approx(0.02)


def test_drawdown_is_measured_from_the_running_peak() -> None:
	equity = pd.Series([100.0, 80.0, 120.0, 90.0])
	assert drawdown(equity).tolist() == pytest.approx([0.0, -0.20, 0.0, -0.25])
	assert max_drawdown(equity) == pytest.approx(-0.25)


def test_equity_that_only_rises_has_no_drawdown() -> None:
	assert max_drawdown(pd.Series([100.0, 110.0, 120.0])) == pytest.approx(0.0)


# --- RATIOS ---


def test_sharpe_and_sortino_count_only_what_beats_the_risk_free_rate() -> None:
	returns = pd.Series([0.03, -0.01, 0.01])  # 0.02, -0.02 and 0 above 4% a year

	ratios = [
		ratio(returns, risk_free_rate=0.04, periods_per_year=4)
		for ratio in (sharpe_ratio, sortino_ratio)
	]

	assert ratios == pytest.approx([0.0, 0.0])


def test_sortino_ignores_the_size_of_gains() -> None:
	# Mean 0.01, and the root mean square of the losses is 0.02 / 2
	returns = pd.Series([0.03, 0.03, 0.0, -0.02])
	assert sortino_ratio(returns, risk_free_rate=0.0, periods_per_year=4) == pytest.approx(2.0)


@pytest.mark.parametrize(
	("gain", "expected"),
	[
		pytest.param(0.5, math.inf, id="only gains"),
		pytest.param(0.0, 0.0, id="nothing happened"),
	],
)
def test_ratios_agree_when_nothing_was_lost(gain, expected) -> None:
	returns = pd.Series([gain] * 4)
	yearly = {"risk_free_rate": 0.0, "periods_per_year": 4}

	assert sharpe_ratio(returns, **yearly) == expected
	assert sortino_ratio(returns, **yearly) == expected
	assert calmar_ratio(gain, 0.0) == expected
	assert profit_factor([gain] * 4) == expected


def test_constant_loss_has_the_worst_sharpe_ratio() -> None:
	returns = pd.Series([-0.5] * 4)
	assert sharpe_ratio(returns, risk_free_rate=0.0, periods_per_year=4) == -math.inf


def test_calmar_ratio_uses_the_size_of_the_drawdown() -> None:
	assert calmar_ratio(0.10, -0.20) == pytest.approx(0.5)


# --- SIGNIFICANCE ---


@pytest.mark.parametrize("periods_per_year", [252, 52])
def test_sharpe_is_tested_on_returns_above_the_risk_free_rate(returns, periods_per_year) -> None:
	excess = returns - 0.05 / periods_per_year
	yearly = {"risk_free_rate": 0.05, "periods_per_year": periods_per_year}

	expected = excess.mean() / excess.sem()

	assert sharpe_tstat(returns, **yearly) == pytest.approx(expected)


def test_pvalue_is_the_chance_of_doing_as_well_by_luck() -> None:
	yearly = {"risk_free_rate": 0.0, "periods_per_year": 252}
	# With 2 returns, a t-statistic of 1 has a chance of 25%
	assert sharpe_pvalue(pd.Series([0.0, 0.02]), **yearly) == pytest.approx(0.25)
	assert sharpe_pvalue(pd.Series([0.01, -0.01]), **yearly) == pytest.approx(0.5)


# --- AGAINST A BENCHMARK ---


def test_twice_the_benchmark_plus_a_constant(benchmark) -> None:
	returns = 2 * benchmark + 0.001

	assert beta(returns, benchmark) == pytest.approx(2.0)
	assert correlation(returns, benchmark) == pytest.approx(1.0)
	assert alpha(returns, benchmark, risk_free_rate=0.0, periods_per_year=252) == pytest.approx(
		0.252
	)


def test_alpha_leaves_out_the_risk_free_rate(benchmark) -> None:
	# Holding cash earns the risk-free rate, which isn't skill
	cash = pd.Series([0.0001] * len(benchmark))
	assert alpha(cash, benchmark, risk_free_rate=0.0252, periods_per_year=252) == pytest.approx(0.0)


def test_benchmark_itself_has_no_active_return(benchmark) -> None:
	assert tracking_error(benchmark, benchmark, periods_per_year=252) == pytest.approx(0.0)
	assert information_ratio(benchmark, benchmark, periods_per_year=252) == pytest.approx(0.0)


# --- ROLLING ---


@pytest.mark.parametrize("periods_per_year", [252, 52])
def test_rolling_metrics_match_the_plain_ones_over_the_last_window(
	returns, benchmark, periods_per_year
) -> None:
	last = returns.tail(WINDOW)
	yearly = {"risk_free_rate": 0.03, "periods_per_year": periods_per_year}

	assert rolling_volatility(returns, WINDOW, periods_per_year=periods_per_year).iloc[
		-1
	] == pytest.approx(volatility(last, periods_per_year=periods_per_year))
	assert rolling_sharpe_ratio(returns, WINDOW, **yearly).iloc[-1] == pytest.approx(
		sharpe_ratio(last, **yearly)
	)
	assert rolling_beta(returns, benchmark, WINDOW).iloc[-1] == pytest.approx(
		beta(last, benchmark.tail(WINDOW))
	)


def test_rolling_drawdown_forgets_older_peaks() -> None:
	equity = pd.Series([100.0, 50.0, 60.0, 54.0])
	assert rolling_max_drawdown(equity, 2).tolist()[1:] == pytest.approx([-0.5, 0.0, -0.1])


# --- TRADES ---


@pytest.mark.parametrize(
	("pnls", "won", "factor", "average"),
	[
		pytest.param([10.0, -5.0, 20.0, -3.0, 18.0], 0.6, 6.0, 8.0, id="mixed"),
		pytest.param([1.0, 2.0, 3.0], 1.0, math.inf, 2.0, id="only wins"),
		pytest.param([-1.0, -2.0], 0.0, 0.0, -1.5, id="only losses"),
		pytest.param([0.0, 4.0, -2.0, -2.0], 0.25, 1.0, 0.0, id="no gain is not a win"),
		pytest.param([], 0.0, 0.0, 0.0, id="no trades"),
	],
)
def test_trade_metrics(pnls, won, factor, average) -> None:
	assert (win_rate(pnls), profit_factor(pnls), expectancy(pnls)) == pytest.approx(
		(won, factor, average)
	)
