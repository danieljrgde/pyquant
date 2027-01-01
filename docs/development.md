# Development

To work on pyquant itself, get the code and install everything with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/danieljrgde/pyquant
cd pyquant
uv sync --all-groups --all-extras
uv run pre-commit install
```

## Checks

These run for every change on GitHub. Run them first yourself:

```bash
uv run ruff check --fix
uv run ruff format
uv run ty check
uv run pytest
```

## Documentation

The pages are Markdown files in `docs/`. This builds them, and stops at any broken link:

```bash
uv run sphinx-build -W docs build/docs
```

Then open `build/docs/index.html` in your browser. After every push to `main` that passes the checks, GitHub publishes the pages at <https://danieljrgde.github.io/pyquant/>.

- **Every Python example runs in the tests,** page by page, from top to bottom. If a `text` block follows an example, it has to be exactly what the example prints. So if you change how pyquant behaves, `tests/test_docs.py` tells you which page is outdated.
- **Each page has one job.** `learn/` teaches step by step, and each chapter uses only what came before. `concepts/` explains why things work as they do. `reference/` is for looking things up.
- **Figures are drawn while building,** by the functions in `docs/figures/`. They run real backtests too. Finished figures are kept, so delete `build/docs` to draw them again after a change in pyquant.
- **The reference comes from the code.** Each name in the pages of `docs/reference/` gets a page with its docstring, and after an attribute, a comment that starts with `#:`. Types and defaults are added from the code, so don't repeat them. The code for this is in `docs/extensions/`.
- **Examples in docstrings are tested too.** They start with `>>>`, and the next line is what they return. If an example defines a strategy, the tests also run it.
- **A metric or plot gets its picture by name.** The one for `sharpe_ratio` is drawn by the function `sharpe_ratio` in `docs/figures/metric_figures.py`. Static plots are in `plot_figures.py`, and interactive ones in `charts.py`.

## Where a change belongs

[](concepts/big-picture.md#where-the-code-is) lists the modules. Two rules decide most cases:

- The exchange knows nothing about money, and the portfolio never decides anything. If a change needs both, it belongs in the broker.
- Whatever users may want to replace is a small base class with one method, as in [](learn/extending/index.md).
