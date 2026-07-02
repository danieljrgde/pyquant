import numpy as np
import pandas as pd
import pytest

from pyquant.utils.metrics import (
	cagr,
	information_ratio,
	max_drawdown,
	sharpe,
	total_return,
	tracking_error,
	win_rate,
)

# -------------------------------- #
# --- RETURN METRICS ------------- #
# -------------------------------- #


def test_total_return_positive_trend() -> None:
	eq = pd.Series([100.0, 110.0, 121.0])
	assert total_return(eq) == pytest.approx(0.21)


def test_total_return_flat() -> None:
	eq = pd.Series([100.0, 100.0, 100.0])
	assert total_return(eq) == pytest.approx(0.0)


def test_total_return_negative() -> None:
	eq = pd.Series([100.0, 80.0])
	assert total_return(eq) == pytest.approx(-0.20)


def test_cagr_single_year() -> None:
	# 252 bars ≈ 1 year; 10% total return → ~10% CAGR
	eq = pd.Series([100.0] * 252 + [110.0])
	result = cagr(eq, p=252)
	assert result == pytest.approx(0.10, abs=0.01)


def test_sharpe_positive_for_uptrend() -> None:
	rng = np.random.default_rng(0)
	r = pd.Series(rng.normal(loc=0.001, scale=0.01, size=500))
	assert sharpe(r) > 0


def test_sharpe_zero_for_flat_returns() -> None:
	r = pd.Series([0.0] * 252)
	result = sharpe(r)
	assert result == pytest.approx(0.0)


# -------------------------------- #
# --- DRAWDOWN METRICS ----------- #
# -------------------------------- #


def test_max_drawdown_known_value() -> None:
	# Peak=120, trough=90 → dd = (90-120)/120 = -0.25
	eq = pd.Series([100.0, 120.0, 90.0, 110.0])
	assert max_drawdown(eq) == pytest.approx(-0.25)


def test_max_drawdown_monotonic_uptrend() -> None:
	eq = pd.Series([100.0, 110.0, 120.0, 130.0])
	assert max_drawdown(eq) == pytest.approx(0.0)


# -------------------------------- #
# --- TRADE METRICS -------------- #
# -------------------------------- #


def test_win_rate_known_value() -> None:
	pnls = [10.0, -5.0, 20.0, -3.0, 15.0]
	assert win_rate(pnls) == pytest.approx(0.6)


def test_win_rate_all_winners() -> None:
	assert win_rate([1.0, 2.0, 3.0]) == pytest.approx(1.0)


def test_win_rate_all_losers() -> None:
	assert win_rate([-1.0, -2.0]) == pytest.approx(0.0)


def test_win_rate_empty() -> None:
	assert win_rate([]) == pytest.approx(0.0)


# -------------------------------- #
# --- BENCHMARK METRICS ---------- #
# -------------------------------- #


def test_tracking_error_identical_series() -> None:
	r = pd.Series([0.01, -0.005, 0.008, 0.003])
	assert tracking_error(r, r) == pytest.approx(0.0)


def test_information_ratio_identical_series() -> None:
	r = pd.Series([0.01, -0.005, 0.008, 0.003])
	# Active return is zero → IR is zero (or inf/nan edge-case, not identical to 0 here)
	# Tracking error is 0, so IR is undefined. Just verify it doesn't raise.
	result = information_ratio(r, r)
	assert result == pytest.approx(0.0)
