# pyquant

**Test trading strategies on past prices, before you risk money on them.**

pyquant replays the past one event at a time. Your strategy sees each price as it arrives, sends orders to a simulated broker, and finds out how much it would have made. It's built like real trading: you have an account at a **broker**, an **exchange** fills your **orders**, and your **portfolio** holds what you own.

This is a complete backtest. It buys a stock on the first day and holds it:

```python
import pandas as pd

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class BuyAndHold(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 50)


aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in pd.read_csv("aapl.csv").itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.date,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)

results = Backtest(BuyAndHold(), Broker(cash=10_000)).run(stream)
print(results)
```

```text
BacktestResults(total_return=20.98%, sharpe_ratio=0.55, max_drawdown=-22.69%, closed_trades=0)
```

## Where to start

::::{grid} 1 1 2 2
:gutter: 3

:::{grid-item-card} Your first backtest
:link: getting-started/first-backtest
:link-type: doc

A step-by-step tutorial: from a table of prices to a strategy you can judge.
:::

:::{grid-item-card} The course
:link: learn/index
:link-type: doc

Learn pyquant step by step, from a single event to a portfolio of stocks. Each chapter adds one idea.
:::

:::{grid-item-card} Trading in ten minutes
:link: getting-started/trading-basics
:link-type: doc

New to trading? Read what orders, spreads, shorts and margin are, in plain words.
:::

:::{grid-item-card} How it works
:link: concepts/big-picture
:link-type: doc

What happens behind the scenes, with diagrams and numbers you can check by hand.
:::

:::{grid-item-card} Complete strategies
:link: learn/complete-strategies/index
:link-type: doc

Five strategies to run, read and change, from a moving average to a model that reads news.
:::

:::{grid-item-card} Reference
:link: reference/index
:link-type: doc

Every class, metric and plot, with its options and an example.
:::
::::

## What you can do

- **Trade many things:** stocks, funds, crypto, currencies, futures and options, in several currencies.
- **Use the data you have:** daily or minute bars, single trades, quotes, or full order books.
- **Place real order types:** market, limit, stop, stop-limit, trailing stop, and brackets with a take-profit and a stop-loss.
- **Pay realistic costs:** commission, spread, slippage, interest and borrowing fees are all on by default, or have a sensible default once you use them. Large orders fill in parts.
- **Judge the result:** return, risk, comparison with a benchmark, and the chance that it was only luck.
- **Replace any part:** write your own commission, slippage, fill rules or instruments.

## What it doesn't do

pyquant doesn't download prices, doesn't trade with real money, and can't tell you whether a strategy will work in the future. [](learn/trust/common-traps.md) lists what a backtest leaves out, and how to avoid fooling yourself.

```{toctree}
:hidden:
:caption: Getting started

getting-started/installation
getting-started/first-backtest
getting-started/trading-basics
```

```{toctree}
:hidden:
:caption: Learn

learn/index
1. Events <learn/events/index>
2. Your first strategy <learn/first-strategy/index>
3. Better orders <learn/orders/index>
4. Can you trust the result? <learn/trust/index>
5. Several symbols <learn/several-symbols/index>
6. More markets <learn/markets/index>
7. Complete strategies <learn/complete-strategies/index>
8. Making it your own <learn/extending/index>
```

```{toctree}
:hidden:
:caption: How it works

concepts/big-picture
concepts/time/index
concepts/orders/index
concepts/fills/index
concepts/account/index
concepts/results/index
```

```{toctree}
:hidden:
:caption: Reference

reference/index
reference/backtest
reference/strategy
reference/events/index
reference/instruments
reference/orders
reference/broker/index
reference/portfolio
reference/market
reference/results
reference/metrics/index
reference/plots/index
```

```{toctree}
:hidden:
:caption: More

troubleshooting
glossary
development
```
