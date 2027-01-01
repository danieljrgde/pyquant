import sys
import threading
import webbrowser
from contextlib import closing
from http.client import HTTPConnection
from types import SimpleNamespace
from urllib.parse import urlsplit

import altair as alt
import numpy as np
import pandas as pd
import pytest
from pandas import Timestamp

from pyquant.performance.plots.interactive import build_equity_chart
from pyquant.performance.results import BacktestResults
from pyquant.portfolio import ClosedTrade


@pytest.fixture
def long_equity() -> pd.Series:
	return pd.Series(np.arange(6_000.0), index=pd.date_range("2024", periods=6_000, freq="5min"))


@pytest.fixture(autouse=True)
def restore_altair_settings():
	settings = [(r, r.active, r.options) for r in (alt.data_transformers, alt.renderers)]
	yield
	for registry, active, options in settings:
		registry.enable(active, **options)


def test_charts_can_exceed_the_default_row_limit(long_equity) -> None:
	alt.data_transformers.enable("default")
	assert build_equity_chart(long_equity).to_dict()


def test_row_limit_chosen_by_the_user_is_kept(long_equity) -> None:
	alt.data_transformers.enable("default", max_rows=100)
	chart = build_equity_chart(long_equity)
	with pytest.raises(alt.MaxRowsError):
		chart.to_dict()


class FakeBrowser:
	"""Loads the page it is told to open, as a real browser does."""

	def __init__(self) -> None:
		self.page: str = ""
		self._loading: threading.Thread | None = None

	def open(self, url: str) -> None:
		self._loading = threading.Thread(target=self._load, args=(url,))
		self._loading.start()

	def wait_for_page(self) -> str:
		"""Return the page that was opened, or nothing if none was."""
		if self._loading is not None:
			self._loading.join(timeout=10)
		return self.page

	def _load(self, url: str) -> None:
		with closing(HTTPConnection(urlsplit(url).netloc, timeout=10)) as connection:
			connection.request("GET", "/")
			self.page = str(connection.getresponse().read(), "utf-8")


@pytest.fixture
def browser(monkeypatch) -> FakeBrowser:
	browser = FakeBrowser()
	monkeypatch.setattr(webbrowser, "get", lambda _using=None: browser)
	return browser


@pytest.fixture
def results(long_equity, aapl) -> BacktestResults:
	trade = ClosedTrade(
		instrument=aapl,
		quantity=1.0,
		entry_price=100.0,
		exit_price=105.0,
		opened_at=Timestamp("2024-01-02"),
		closed_at=Timestamp("2024-01-03"),
		commission=0.0,
		pnl=5.0,
	)
	return BacktestResults(long_equity + 1.0, [trade], [], [], realized_pnl=5.0)


# Altair never closes the small server it sends the page from
@pytest.mark.filterwarnings("ignore:unclosed <socket:ResourceWarning")
@pytest.mark.parametrize(
	("plot", "title"),
	[
		("dashboard", "Trade P&L"),
		("equity", "Equity Curve"),
		("cumulative_returns", "Cumulative Return"),
		("drawdown", "Drawdown"),
		("returns", "Return Distribution"),
		("trades", "Trade P&L Distribution"),
	],
)
def test_plots_open_in_the_browser_from_a_script(results, browser, plot, title) -> None:
	getattr(results.interactive_plots, plot)()

	assert f'"{title}"' in browser.wait_for_page()
	assert alt.renderers.active == "default"


def test_plots_are_shown_inside_a_notebook(results, browser, monkeypatch) -> None:
	shown: list[object] = []
	notebook = SimpleNamespace(get_ipython=lambda: SimpleNamespace(kernel="a kernel"))
	monkeypatch.setitem(sys.modules, "IPython", notebook)
	monkeypatch.setitem(sys.modules, "IPython.display", SimpleNamespace(display=shown.append))

	results.interactive_plots.equity()

	assert len(shown) == 1
	assert not browser.wait_for_page()


def test_renderer_chosen_by_the_user_is_kept(results, browser, monkeypatch) -> None:
	shown: list[object] = []
	monkeypatch.setitem(sys.modules, "IPython", SimpleNamespace(get_ipython=lambda: None))
	monkeypatch.setitem(sys.modules, "IPython.display", SimpleNamespace(display=shown.append))

	alt.renderers.enable("html")

	results.interactive_plots.equity()

	assert len(shown) == 1
	assert not browser.wait_for_page()
