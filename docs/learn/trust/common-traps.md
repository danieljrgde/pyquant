# Common traps

If a backtest looks wonderful, the most likely reason is a mistake. These are the usual ones, and what to do about each.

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

(trying-until-something-works)=
## 1. Trying until something works

Throw a coin to decide when to buy and sell. Of course, that can't work. But if you throw 100 coins, one of them will look like a genius:

```python
import random

from pyquant import Backtest, Broker, Strategy

bars = list(stream)
past, future = bars[:500], bars[500:]


class CoinFlip(Strategy):
	def __init__(self, seed: int) -> None:
		self.coin = random.Random(seed)

	def on_bar(self, bar: Bar) -> None:
		if self.broker.open_orders() or self.coin.random() > 0.05:
			return
		held = self.portfolio.quantity_held(bar.symbol)
		if held:
			self.sell(bar.instrument, held)
		else:
			self.buy(bar.instrument, self.portfolio.cash * 0.95 // bar.close)


def test(seed: int, period: list[Bar]) -> float:
	return Backtest(CoinFlip(seed), Broker(cash=10_000)).run(period).total_return


best = max(range(100), key=lambda seed: test(seed, past))
print(f"Best of 100 coins, on the past: {test(best, past):>6.0%}")
print(f"The same coin afterwards:       {test(best, future):>6.0%}")
```

```text
Best of 100 coins, on the past:    72%
The same coin afterwards:          -6%
```

```{eval-rst}
.. plot:: figures/results.py lucky_coins
   :alt: How 100 random strategies did in the past, as a histogram. The best one is far to the right, and where it ended afterwards is near zero.
```

The same happens when you try 100 settings of a real strategy, and keep the best. It's called {term}`overfitting`.

**What to do:**

1. **Split your data.** Develop on the first part, and don't touch the rest.
2. When you're done, **test once** on the rest. If you then change something, that part is used up.
3. **Prefer few settings,** and values whose neighbors work too.
4. **Have a reason** why it should work, before you look at the data.

(knowing-the-future)=
## 2. Knowing the future

pyquant makes sure that no order uses later prices. But it can't check the data you bring:

| The trap | Instead |
|---|---|
| An average over the whole table | Calculate in the strategy, with `recent_bars` |
| Company figures dated at the end of the quarter | Use the day when they were published |
| A model trained on later years | Train it only on what came before |

[](../../concepts/time/no-look-ahead.md) shows how a single slip turns 100 into 7,000.

(only-the-survivors)=
## 3. Only the survivors

You test on 50 well-known companies. They're well known *because* they did well. Those that went bankrupt aren't on your list, so every strategy looks good. This is {term}`survivorship bias`.

**What to do:** use the list as it was back then, including the companies that disappeared. If you can't get it, test on index funds, or compare with holding the same list.

## 4. Too little evidence

Eight trades in two good years prove nothing. Ask how likely your result would be by chance:

```python
from sma_crossover import SmaCrossover

results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
print(f"{results.sharpe_pvalue:.0%}")
```

```text
7%
```

So a strategy without any skill would look this good in 7 of 100 cases. Below 5% is the usual limit, but only if you tested **one** idea. Try 20, and one of them gets there by accident.

**What to do:** use data with good and bad markets. For stocks, include 2008, 2020 and 2022.

## 5. What a backtest leaves out

No backtest is complete. This is what pyquant simplifies:

| In reality | In pyquant | Makes results |
|---|---|---|
| Your orders move the price | They don't | Too good, for large orders |
| Orders take time to arrive | They arrive at once | Too good, for fast strategies |
| Others are in line before your limit order | With bars, touching the price is enough | A bit too good |
| Brokers check your margin all day | With bars, only at the close | Too good, with high leverage |
| Some shares can't be borrowed | They always can | Too good, for shorts |
| Cash earns interest | It doesn't | A bit too bad |
| Taxes | None | Too good |

## A checklist

Before you believe a result, ask:

- [ ] Does it beat the benchmark, after costs?
- [ ] Does it still work with double the costs?
- [ ] Does it work on data I didn't use while developing?
- [ ] Do slightly different settings work too?
- [ ] Are there enough trades, in good and bad markets?
- [ ] Can I explain in one sentence why it makes money, and who loses it?

And if everything looks perfect, look for the mistake. There usually is one.

## Exercise

Find the best `short` setting of `SmaCrossover` from 5 to 45 in steps of 5, on the first 500 bars. Then test it on the rest.

:::{dropdown} Solution
```python
def run(short: int, period: list[Bar]) -> float:
	return Backtest(SmaCrossover(short=short), Broker(cash=10_000)).run(period).total_return


best = max(range(5, 50, 5), key=lambda short: run(short, past))
print(f"best: {best} days")
print(f"past:   {run(best, past):>5.0%}")
print(f"future: {run(best, future):>5.0%}")
```

```text
best: 5 days
past:     49%
future:  -13%
```

The winner of the past lost money afterwards. If you had seen only the first number, you'd have invested in it.
:::

## What you learned

- Trying many things and keeping the best is the easiest way to fool yourself.
- Keep some data that you never look at until the end.
- A good result needs enough trades, fair data and a reason.

That's the end of Part 4. Next, you [trade more than one stock](../several-symbols/index.md).
