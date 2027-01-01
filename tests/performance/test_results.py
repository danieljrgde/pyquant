import numpy as np
import pandas as pd
import pytest

from pyquant.performance.results import BacktestResults


def make_results(
	equity: pd.Series, benchmark: pd.Series | None = None, **yearly
) -> BacktestResults:
	return BacktestResults(equity, [], [], [], realized_pnl=0.0, benchmark=benchmark, **yearly)


@pytest.fixture
def closes() -> pd.Series:
	"""End-of-day equity over 60 business days."""
	returns = np.random.default_rng(0).normal(0.001, 0.01, 60)
	days = pd.bdate_range("2024-01-02", periods=60)
	return pd.Series(100_000 * np.cumprod(1 + returns), index=days)


@pytest.fixture
def intraday(closes) -> pd.Series:
	"""The same closes at 16:00, after a lower point at 12:00 on every day but the first."""
	noon = closes.iloc[1:] * 0.97
	points: pd.Series = pd.concat(
		[
			closes.set_axis(closes.index + pd.Timedelta(hours=16)),
			noon.set_axis(noon.index + pd.Timedelta(hours=12)),
		]
	)
	return points.sort_index()


@pytest.mark.parametrize(
	"metric",
	["cagr", "volatility", "sharpe_ratio", "sortino_ratio", "sharpe_tstat", "sharpe_pvalue"],
)
def test_ratios_are_the_same_for_intraday_and_daily_points(closes, intraday, metric) -> None:
	daily_value = getattr(make_results(closes), metric)

	assert getattr(make_results(intraday), metric) == pytest.approx(daily_value)


def test_max_drawdown_includes_moves_within_the_day(closes, intraday) -> None:
	assert make_results(intraday).max_drawdown < make_results(closes).max_drawdown


def test_first_day_counts_when_it_has_several_points() -> None:
	times = pd.DatetimeIndex(["2024-01-02 09:30", "2024-01-02 16:00", "2024-01-03 16:00"])
	results = make_results(pd.Series([100.0, 110.0, 99.0], index=times))

	assert results.daily_returns.tolist() == pytest.approx([0.10, -0.10])
	assert list(results.daily_returns.index) == list(pd.DatetimeIndex(["2024-01-02", "2024-01-03"]))


@pytest.mark.parametrize("time_zone", [None, "America/New_York"])
def test_benchmark_is_matched_by_day_and_not_by_time(closes, intraday, time_zone) -> None:
	results = make_results(intraday.tz_localize(time_zone), benchmark=closes)

	assert results.beta == pytest.approx(1.0)
	assert results.correlation == pytest.approx(1.0)


def test_day_follows_the_time_zone_of_the_timestamps() -> None:
	# 20:00 in New York is already the next day in UTC
	times = pd.DatetimeIndex(["2024-01-02 20:00", "2024-01-03 20:00"], tz="America/New_York")
	results = make_results(pd.Series([100.0, 101.0], index=times))

	assert list(results.daily_equity.index) == list(pd.DatetimeIndex(["2024-01-02", "2024-01-03"]))


def test_benchmark_without_dates_is_refused(closes) -> None:
	results = make_results(closes, benchmark=closes.reset_index(drop=True))

	with pytest.raises(TypeError, match="DatetimeIndex"):
		_ = results.beta


def test_weekly_points_stay_as_they_are() -> None:
	weeks = pd.date_range("2024-01-05", periods=53, freq="W-FRI")
	results = make_results(
		pd.Series(np.linspace(100.0, 110.0, 53), index=weeks), periods_per_year=52
	)

	assert results.cagr == pytest.approx(0.10)


@pytest.mark.parametrize(
	("table", "column"),
	[("orders_table", "type"), ("fills_table", "symbol"), ("trades_table", "pnl")],
)
def test_tables_keep_their_columns_without_rows(closes, table, column) -> None:
	assert getattr(make_results(closes), table)[column].empty


def test_yearly_settings_reach_every_metric_that_needs_them(closes) -> None:
	benchmark = closes.iloc[::-1].set_axis(closes.index)
	plain = make_results(closes, benchmark)
	weekly = make_results(closes, benchmark, periods_per_year=52)
	with_rate = make_results(closes, benchmark, risk_free_rate=0.05)

	scale = np.sqrt(52 / 252)
	for metric in (
		"volatility",
		"sharpe_ratio",
		"sortino_ratio",
		"tracking_error",
		"information_ratio",
	):
		assert getattr(weekly, metric) == pytest.approx(getattr(plain, metric) * scale)
	assert weekly.alpha == pytest.approx(plain.alpha * 52 / 252)
	assert weekly.sharpe_tstat == pytest.approx(plain.sharpe_tstat)
	for metric in ("sharpe_ratio", "sortino_ratio", "sharpe_tstat"):
		assert getattr(with_rate, metric) < getattr(plain, metric)
	assert with_rate.sharpe_pvalue > plain.sharpe_pvalue
	assert with_rate.alpha == pytest.approx(plain.alpha - 0.05 * (1 - plain.beta))


def test_rolling_over_all_days_gives_the_plain_metrics(closes) -> None:
	benchmark = closes.iloc[::-1].set_axis(closes.index)
	results = make_results(closes, benchmark, periods_per_year=52, risk_free_rate=0.05)
	rolling = results.rolling(len(results.daily_returns))

	for metric in ("volatility", "sharpe_ratio", "beta", "information_ratio"):
		assert getattr(rolling, metric).iloc[-1] == pytest.approx(getattr(results, metric))
	assert results.rolling(len(closes)).max_drawdown.iloc[-1] == pytest.approx(results.max_drawdown)


def test_benchmark_metric_without_a_benchmark_is_refused(closes) -> None:
	with pytest.raises(ValueError, match="No benchmark provided"):
		_ = make_results(closes).beta


def test_summary_lists_benchmark_metrics_only_with_a_benchmark(closes) -> None:
	assert "beta" not in make_results(closes).summary()
	assert make_results(closes, closes).summary()["beta"] == pytest.approx(1.0)


def test_year_without_periods_is_refused(closes) -> None:
	with pytest.raises(ValueError, match="periods_per_year"):
		make_results(closes, periods_per_year=0)
