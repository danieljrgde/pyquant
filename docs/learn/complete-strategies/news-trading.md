# News trading with a model

**The idea:** a good headline moves the price, and not all at once. Let a model learn from old headlines which words came before rising prices. Then buy when a new headline looks promising, and sell a week later.

This example brings together most of the course: your own events, a model, and the rule that it may only learn from the past.

## The model

It remembers what the price did after each word, and takes the average for a new headline:

```{literalinclude} ../../../examples/news_trading.py
:language: python
:start-at: "class News(Event)"
:end-before: "class NewsTrading"
```

It's tiny on purpose. Anything with a `predict` can take its place: a model from scikit-learn, a neural network, or a language model.

## The strategy

```{literalinclude} ../../../examples/news_trading.py
:language: python
:start-at: "class NewsTrading"
:end-before: "def make_prices_and_news"
```

- `on_news` is called for each headline. The news comes at 18:00, after the market has closed, so the order fills the next morning.
- `on_bar` counts the days, and sells when they're over.
- The model is passed in. So you can test another one without touching the strategy.

## Train on the past, trade on the future

This is the most important part. If the model had seen the headlines it trades on, it would know the answers already. So everything before July 2023 is for learning, and the rest for trading:

```{mermaid}
flowchart LR
    old["Headlines and prices<br/>until June 2023"] -->|learn| model["WordModel"]
    new["Headlines and prices<br/>from July 2023"] --> backtest["Backtest"]
    model --> backtest
```

```python
import news_trading
import pandas as pd

prices, news = news_trading.make_prices_and_news()
today = pd.Timestamp("2023-07-01")
model = news_trading.train(prices[prices.index < today], news[news.index < today])

for headline in ("wins large contract", "strong demand for new product", "loses large contract"):
	print(f"{model.predict(headline):+.1%}  {headline}")
```

```text
+1.6%  wins large contract
+1.5%  strong demand for new product
-2.1%  loses large contract
```

`train` has one more detail. It looks at the price five days after each headline. For headlines at the end of June, those five days are in July, so it leaves them out.

Now run it on the rest:

```python
from pyquant import Backtest, Bar, Broker, EventStream, Stock

demo = Stock(symbol="DEMO")
later = prices[prices.index >= today]

stream = EventStream()
for row in later.itertuples():
	stream.add(
		Bar(
			instrument=demo,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)
for time, headline in news[news.index >= today].items():
	stream.add(news_trading.News(timestamp=time, symbol="DEMO", headline=headline))

strategy = news_trading.NewsTrading(demo, model)
results = Backtest(strategy, Broker(cash=100_000)).run(stream)
print(results)
print(f"the stock itself: {later['close'].iloc[-1] / later['close'].iloc[0] - 1:.1%}")
```

```text
BacktestResults(total_return=11.04%, sharpe_ratio=1.41, max_drawdown=-4.39%, closed_trades=5)
the stock itself: -37.4%
```

```{eval-rst}
.. plot:: figures/results.py news_trading
   :alt: Above, a falling price with marks for the trades. Below, the growth of the strategy, which rises in a few steps while the stock falls.
```

The stock fell, and the strategy still gained, because it was only invested for a few days after good news.

Don't get excited. The prices in this example were **made** to react to the headlines, for five days. Real markets react within seconds, and a handful of trades proves little.

## What the model got wrong

```python
for word in ("record", "wins", "profit"):
	print(f"{word:<7}{model.effects[word]:+.1%}")
```

```text
record +2.2%
wins   +6.2%
profit -1.7%
```

"Record profit this quarter" is good news, but the model is suspicious of it. It has seen "profit" in "profit warning" as well. A model that only counts words can't know better. One that reads whole sentences could.

## Things to try

- Sell short after bad news, with `Broker(short_selling=True)`.
- Use pairs of words instead of single ones, such as "record profit".
- Move `today` to 2022. What happens with much less to learn from?

That's the end of Part 7. If something in pyquant doesn't fit your idea, [make it your own](../extending/index.md).
