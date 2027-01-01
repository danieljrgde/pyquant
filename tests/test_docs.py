"""Runs every Python example in the README, the docs and the docstrings.

The examples of a page share their variables, from top to bottom. If a `text` block follows
an example, it has to be exactly what the example prints.
"""

import doctest
import importlib
import logging
import pkgutil
import re
from collections.abc import Iterator
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from sample_data import make_prices
from sma_crossover import SmaCrossover

import pyquant
from pyquant import Backtest, Bar, Broker, Currency, FXRate, Stock, Strategy
from pyquant.performance.plots import interactive

ROOT = Path(__file__).parents[1]
EXAMPLE = re.compile(
	r"^```python\n(?P<code>.*?)^```\n(?:\n```text\n(?P<output>.*?)^```$)?", re.MULTILINE | re.DOTALL
)
PAGES = [
	page
	for page in [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
	if EXAMPLE.search(page.read_text())
]
DOCSTRINGS = [
	docstring
	for module in pkgutil.walk_packages(pyquant.__path__, "pyquant.")
	for docstring in doctest.DocTestFinder().find(importlib.import_module(module.name))
	if docstring.examples
]


@pytest.fixture(autouse=True)
def _workplace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
	"""A folder with aapl.csv, where plots don't open any windows."""
	monkeypatch.chdir(tmp_path)
	monkeypatch.setattr(plt, "show", lambda: plt.close("all"))
	monkeypatch.setattr(interactive, "_show", lambda chart: chart.to_dict())

	make_prices().to_csv("aapl.csv")
	yield
	logging.getLogger("pyquant").setLevel(logging.NOTSET)  # one page changes it


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT)))
def test_examples_run_and_print_what_the_page_says(
	page: Path, capsys: pytest.CaptureFixture[str]
) -> None:
	text = page.read_text()
	variables: dict[str, object] = {"__name__": "__main__"}
	for example in EXAMPLE.finditer(text):
		line = text.count("\n", 0, example.start("code"))
		code = "\n" * line + example["code"]  # so that errors show the line in the page
		exec(compile(code, page, "exec"), variables)  # noqa: S102 - our own pages
		printed = capsys.readouterr().out
		if example["output"] is not None:
			assert printed == example["output"], f"{page.name}:{line} prints something else"


@pytest.mark.parametrize("docstring", DOCSTRINGS, ids=lambda docstring: docstring.name)
def test_docstring_examples_show_what_they_return(docstring: doctest.DocTest) -> None:
	variables: dict[str, object] = {"__name__": docstring.name}
	docstring.globs = variables
	messages: list[str] = []

	doctest.DocTestRunner().run(docstring, out=messages.append, clear_globs=False)

	assert not messages, "".join(messages)
	_use_in_a_backtest(variables)


def _use_in_a_backtest(variables: dict[str, object]) -> None:
	"""Run the strategies and brokers of an example, which defines them but may not use them."""
	prices = make_prices(days=100)
	bars = [
		Bar(instrument=Stock(symbol="AAPL"), timestamp=day, **{str(k): v for k, v in row.items()})
		for day, row in prices.iterrows()
	]
	rate = FXRate(timestamp=prices.index[0], base=Currency.EUR, quote=Currency.USD, rate=1.10)
	for value in variables.values():
		if isinstance(value, type) and issubclass(value, Strategy) and value is not Strategy:
			Backtest(value(), Broker(cash=100_000)).run([rate, *bars])
		elif isinstance(value, Broker) and value.now is None:
			results = Backtest(SmaCrossover(), value).run([rate, *bars])
			assert results.orders, "the broker of the example was never asked to trade"
