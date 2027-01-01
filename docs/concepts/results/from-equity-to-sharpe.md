# From equity to a Sharpe ratio

The Sharpe ratio is the most used number in this field, and it looks mysterious. But it takes only four steps, and you can do them in pandas.

:::{dropdown} Load the prices first
```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")
prices = make_prices()

stream = EventStream()
for row in prices.itertuples():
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
```
:::

```python
from pyquant import Backtest, Broker
from sma_crossover import SmaCrossover

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
```

## Step 1: one value per day

Your equity is recorded at each moment. With minute bars, that's hundreds of times a day. The yearly numbers use only the last one of each day:

```python
equity = results.daily_equity
print(equity.iloc[60:63].round(2).to_string())
```

```text
2022-03-28    10000.00
2022-03-29    10000.00
2022-03-30    10147.36
Freq: B
```

A day is a calendar day in the time zone of your timestamps.

## Step 2: how much it changed

```python
returns = equity.pct_change().dropna()
print(returns.iloc[60:62].round(5).to_string())
```

```text
2022-03-29    0.00000
2022-03-30    0.01474
Freq: B
```

## Step 3: the average and the spread

On average, how much did you earn per day? And how much did it vary?

```python
print(f"average day:        {returns.mean():.4%}")
print(f"standard deviation: {returns.std():.4%}")
```

```text
average day:        0.0554%
standard deviation: 1.0287%
```

The **standard deviation** says how far a usual day is from the average. Here, a usual day goes up or down by much more than the average gain. That's normal. The gain is hard to see in the noise.

## Step 4: divide, and scale to a year

$$
\text{Sharpe} = \sqrt{252} \times \frac{\text{average}}{\text{standard deviation}}
$$

```python
by_hand = 252**0.5 * returns.mean() / returns.std()
print(f"{by_hand:.4f}")
print(f"{results.sharpe_ratio:.4f}")
```

```text
0.8551
0.8551
```

Why the square root? A year has 252 trading days. The gains add up, so they grow 252 times. But ups and downs partly cancel each other out, so they grow only $\sqrt{252}$ times. Dividing one by the other leaves $\sqrt{252}$.

## Settings for yearly numbers

```python
with_settings = Backtest(SmaCrossover(), Broker(cash=10_000)).run(
	stream,
	risk_free_rate=0.03,  # what you'd earn without risk, such as in a savings account
	periods_per_year=252,  # trading days in a year
)
print(f"{with_settings.sharpe_ratio:.2f}")
```

```text
0.67
```

- `periods_per_year` is 252 for stocks. Use 365 for crypto, which trades every day, and 52 for weekly bars. With a wrong number, all yearly values are wrong.
- `risk_free_rate` is subtracted from your return. What you could have earned without any risk isn't your achievement.

## Which numbers use what

| Uses each point | Uses one value per day |
|---|---|
| `total_return`, `max_drawdown` | `volatility`, `sharpe_ratio`, `sortino_ratio`, `alpha`, `beta` and the other yearly ones |

A fall within a day is a real fall, so the drawdown includes it.

```{note}
A ratio is infinite if there was a gain without any loss or risk, 0 if nothing happened, and NaN if there are too few days.
```

## The same over time

`results.rolling(60)` does these steps again for each day, with only the last 60. It has `volatility`, `max_drawdown`, `sharpe_ratio`, `beta` and `information_ratio`, each as a pandas series.

Next: [how sure can you be?](was-it-luck.md)
