# What is an event?

Think of what happens to a stock in a few days. Its price moves. It pays a dividend. A newspaper writes about it. Each of these happens **at a certain moment**, and after it, you know something new.

That's an event: **something that happens at one moment.**

```{eval-rst}
.. plot:: figures/timeline.py three_days
   :alt: A line of time with six events on it: a bar, a dividend, a bar, news, a bar and a timer.
```

A backtest walks along this line from left to right. At each event, it asks your strategy: *you now know this, what do you want to do?*

## Create one

The simplest event is a {py:class}`~pyquant.Timer`. It's an alarm, so it only has a time:

```python
from pyquant import Timer

alarm = Timer(timestamp="2024-01-31")
print(alarm.timestamp)
```

```text
2024-01-31 00:00:00
```

`timestamp` is the moment when it happens. **Every event has one**, because without it, nobody could say what came first.

## Add facts

Most events also say *what* happened. A {py:class}`~pyquant.Dividend` is money that a company pays to its shareholders, so it says which company, and how much:

```python
from pyquant import Dividend

dividend = Dividend(timestamp="2024-02-09", symbol="AAPL", amount_per_share=0.24)

print(dividend.symbol)
print(dividend.amount_per_share)
```

```text
AAPL
0.24
```

You always create events like this: the name of the class, and then each fact by its name. Afterwards, you read a fact with a dot.

## Writing times

You can write a time in several ways. These are all the same moment:

```python
from datetime import date

from pyquant import Timestamp

print(Timer(timestamp="2024-01-31").timestamp)
print(Timer(timestamp=date(2024, 1, 31)).timestamp)
print(Timer(timestamp=Timestamp(2024, 1, 31)).timestamp)
```

```text
2024-01-31 00:00:00
2024-01-31 00:00:00
2024-01-31 00:00:00
```

A date without a time means midnight, the start of that day. Add the time if it matters: `"2024-01-31 14:30"`.

## Mistakes are caught early

If you forget a fact, or write something that could mean two things, you get an error right away:

```python
for wrong in ({"timestamp": "01/02/2024"}, {"timestamp": "2024-01-31", "price": 10}, {}):
	try:
		Timer(**wrong)
	except ValueError as error:
		print(error.errors()[0]["msg"].split(". ")[0])
```

```text
Value error, '01/02/2024' isn't a clear time
Extra inputs are not permitted
Field required
```

The first could be 1 February or 2 January. The second has a fact that a timer doesn't know, and the third has no time at all.

This is on purpose. A wrong date in a backtest doesn't crash, it gives you a wrong result that looks right.

## The kinds of events

You'll meet these again. For now, just see that they're all the same idea:

| Event | What happened | You meet it in |
|---|---|---|
| {py:class}`~pyquant.Bar` | A day of trading is over, and these were its prices | [The next chapter](your-first-bar.md) |
| {py:class}`~pyquant.Trade`, {py:class}`~pyquant.Quote` | Someone traded, or offers a new price | [](../markets/order-books.md) |
| {py:class}`~pyquant.Dividend`, {py:class}`~pyquant.Split` | The company did something with its shares | [](../markets/splits-and-dividends.md) |
| {py:class}`~pyquant.Timer` | A moment you chose has come | [](../several-symbols/timers.md) |
| Your own | Anything you like, such as news | [](your-own-events.md) |

## Exercise

Nvidia split its stock on 10 June 2024. For each old share, you got 10 new ones. Look up {py:class}`~pyquant.Split` in the reference, and create the event.

:::{dropdown} Solution
```python
from pyquant import Split

split = Split(timestamp="2024-06-10", symbol="NVDA", ratio=10)
print(split.symbol, split.ratio)
```

```text
NVDA 10.0
```
:::

## What you learned

- An event is something that happens at one moment.
- Every event has a `timestamp`. Most have more facts.
- Unclear or missing facts are refused when you create the event.

Next: [the event you'll use most](your-first-bar.md).
