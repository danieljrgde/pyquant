# The big picture

pyquant is laid out like real trading. If you know who does what in the real world, you know where to look in the code.

| In the real world | In pyquant | What it does |
|---|---|---|
| You, with your plan | {py:class}`~pyquant.Strategy` | Looks at the market and decides |
| Your broker | {py:class}`~pyquant.Broker` | Takes your orders, checks that you can pay, charges you |
| The stock exchange | the exchange inside the broker | Holds open orders and fills them |
| The market | {py:class}`~pyquant.Market` | The latest prices, quotes and order books |
| Your account statement | {py:class}`~pyquant.Portfolio` | Cash, positions, profit and loss |
| Time passing | {py:class}`~pyquant.Backtest` | Replays the past, event by event |
| Looking back | {py:class}`~pyquant.BacktestResults` | Tells you how it went |

## The parts and how they relate

```{mermaid}
flowchart TB
    data[("Your data")] -->|events| backtest[Backtest]
    backtest -->|"1: each event"| broker
    backtest -->|"2: the same event"| strategy[Strategy]
    strategy -->|orders| broker

    subgraph account ["Your account"]
        broker[Broker] -->|"open orders"| exchange[Exchange]
        exchange -->|fills| broker
        broker -->|"new prices"| market[Market]
        broker -->|"what you got and paid"| portfolio[Portfolio]
    end

    strategy -.->|reads| portfolio
    strategy -.->|reads| market
```

Solid arrows pass something on. Dotted arrows only read. When all events are through, the backtest turns what the broker recorded into {py:class}`~pyquant.BacktestResults`.

A few rules keep this simple:

- **You create three things:** a strategy, a broker and a backtest. The broker creates the exchange, the market and the portfolio for you.
- **A strategy only ever talks to its broker.** `self.buy(...)` is short for placing an order there, and `self.portfolio` and `self.market` are short for `self.broker.portfolio` and `self.broker.market`.
- **The exchange knows nothing about money.** It says "10 shares at 101.50". Whether you can pay that, and what it costs, is up to the broker.
- **The portfolio never decides.** It only records.
- **The strategy knows nothing about the past or the future of the run.** It sees one event at a time, as you would live.

```python
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class Curious(Strategy):
	def on_start(self) -> None:
		print("same portfolio:", self.portfolio is self.broker.portfolio)
		print("same market:   ", self.market is self.broker.market)


aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in make_prices().itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)

broker = Broker(cash=10_000)
results = Backtest(Curious(), broker).run(stream)
print("my broker:     ", broker.portfolio.total_equity)
```

```text
same portfolio: True
same market:    True
my broker:      10000.0
```

Because you created the broker, you can still look at it after the run.

## Everything that happens is an event

A backtest is a list of events in time order, the **stream**. Prices are events, but so are stock splits, dividends and alarms you set yourself.

```{mermaid}
flowchart LR
    Event --> MarketEvent["MarketEvent<br/><i>orders can fill on it</i>"]
    MarketEvent --> Bar
    MarketEvent --> Trade
    MarketEvent --> Quote
    MarketEvent --> BookSnapshot
    MarketEvent --> BookUpdate
    Event --> others["Other things<br/>that happen"]
    others --> Split
    others --> Dividend
    others --> FXRate
    others --> SessionChange
    Event --> Timer["Timer<br/><i>an alarm you set</i>"]
    Event --> yours["Your own events"]
    Event --> reports["Reports about your orders"]
    reports --> Fill
    reports --> OrderUpdate
```

You add these to an {py:class}`~pyquant.EventStream`, except for the reports: the broker makes those. Your strategy gets each event in the method named after it: a `Bar` in `on_bar`, and your own `News` in `on_news`.

Because a strategy only reacts to events, it doesn't matter where they come from. The same strategy runs on daily bars from a file or on trades from a database.

## What you can trade

Everything you trade is an **instrument**. It has a symbol and a currency, and knows what a quantity is worth and how much margin it needs.

```{mermaid}
flowchart LR
    Instrument --> Spot["Spot<br/><i>you own it</i>"]
    Instrument --> Derivative["Derivative<br/><i>a contract that can expire</i>"]
    Spot --> Stock
    Spot --> ETF
    Spot --> SpotCrypto
    Spot --> ForexPair
    Derivative --> Future
    Derivative --> Option
```

An instrument is only a description, so you can create it anywhere. Two instruments with the same content are equal:

```python
print(Stock(symbol="AAPL") == Stock(symbol="AAPL"))
```

```text
True
```

The **symbol** is what connects things. Bars, orders and positions belong together if they have the same symbol, so each symbol must be unique.

## Orders, fills, positions and trades

These four are easy to mix up:

| | What it is | Example |
|---|---|---|
| {py:class}`~pyquant.Order` | What you **asked** for | "Buy 100 at 50 or better" |
| {py:class}`~pyquant.Fill` | What you **got**, one part at a time | "60 at 50.00", later "40 at 49.90" |
| {py:class}`~pyquant.Position` | What you **hold** now | "100, on average for 49.96" |
| {py:class}`~pyquant.ClosedTrade` | What a position **earned**, once it's closed | "+212 after commission" |

```{mermaid}
flowchart LR
    Order -->|"has one or more"| Fill
    Fill -->|"opens, grows or shrinks"| Position
    Position -->|"becomes, when nothing is left"| ClosedTrade
```

One more word has two meanings. A {py:class}`~pyquant.Trade` is an event: someone *else* traded in the market. Your own are fills.

## Where the code is

| Module | What it holds |
|---|---|
| `strategy.py` | The base class for your strategies |
| `backtest.py` | Runs a strategy on past data |
| `orders.py` | What you ask for and what you get: orders and fills |
| `portfolio.py` | Cash, positions, profit and loss |
| `events.py` | What happens besides prices |
| `broker/` | Your account: takes orders, checks buying power and margin, charges commission |
| `exchange/` | The simulated exchange: holds open orders and fills them, with spread and slippage |
| `market/` | What you can trade and its prices |
| `performance/` | Results, metrics and plots |

You never need these paths. Everything on this page can be imported from `pyquant` itself.

Next: [how pyquant handles time](time/index.md).
