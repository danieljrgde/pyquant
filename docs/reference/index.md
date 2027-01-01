# Reference

Every public class and function has a page of its own: what it does, its options, an example you can copy, and each method in detail. To learn how they work together, start with [](../concepts/big-picture.md).

## Running a backtest

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Backtest
:link: backtest
:link-type: doc

The event stream, and what replays it.
:::

:::{grid-item-card} Strategy
:link: strategy
:link-type: doc

Where you decide what to trade.
:::

:::{grid-item-card} Events
:link: events/index
:link-type: doc

Prices, dividends, timers, and your own.
:::
::::

## Trading

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Instruments
:link: instruments
:link-type: doc

Stocks, futures, options and more.
:::

:::{grid-item-card} Orders
:link: orders
:link-type: doc

Orders, their options, and fills.
:::

:::{grid-item-card} Broker
:link: broker/index
:link-type: doc

Your account, its costs and its fill rules.
:::

:::{grid-item-card} Portfolio
:link: portfolio
:link-type: doc

Cash, positions and closed trades.
:::

:::{grid-item-card} Market
:link: market
:link-type: doc

The latest prices and order books.
:::
::::

## Judging the result

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Results
:link: results
:link-type: doc

What a backtest did, and how well.
:::

:::{grid-item-card} Metrics
:link: metrics/index
:link-type: doc

Each number with its formula.
:::

:::{grid-item-card} Plots
:link: plots/index
:link-type: doc

Each plot with a picture.
:::
::::

Unless a page says otherwise, import everything directly from `pyquant`:

```python
from pyquant import Backtest, Broker, Strategy
```
