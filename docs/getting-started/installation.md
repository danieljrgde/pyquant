# Installation

pyquant needs Python 3.15 or newer. Install it from GitHub:

::::{tab-set}

:::{tab-item} uv
```bash
uv add "pyquant[plots,stats] @ git+https://github.com/danieljrgde/pyquant"
```
:::

:::{tab-item} pip
```bash
pip install "pyquant[plots,stats] @ git+https://github.com/danieljrgde/pyquant"
```
:::

::::

```{warning}
Don't run `pip install pyquant`. The package with that name on PyPI is an unrelated project.
```

The words in brackets are optional extras:

| Extra | Adds | You need it for |
|---|---|---|
| `plots` | matplotlib and altair | `results.static_plots` and `results.interactive_plots` |
| `stats` | scipy | `results.sharpe_pvalue` |

Without them, everything else still works.

## Check that it works

```python
from pyquant import Broker

print(Broker(cash=10_000).portfolio.total_equity)
```

```text
10000.0
```

## Data for the examples

The examples in these docs run on made-up prices, so you need no data to try them. They come from [`sample_data.py`](https://github.com/danieljrgde/pyquant/blob/main/examples/sample_data.py), a small file in the `examples` folder. Save it next to your own script to follow along. It has one function:

```python
from sample_data import make_prices

prices = make_prices()  # a pandas table, as you would get from a file
print(prices.head(3))
```

```text
             open    high    low   close   volume
date                                             
2022-01-03  99.02   99.41  98.68   99.13  4542109
2022-01-04  99.18   99.85  98.72   98.93  2353954
2022-01-05  99.00  101.45  98.72  101.31  4936412
```

Next, write [your first backtest](first-backtest.md).
