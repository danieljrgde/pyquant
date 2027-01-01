# Time

In real life, you can't act on tomorrow's prices. In a backtest you could, by accident, because the whole table is already on your computer. How pyquant handles time decides whether you can believe the result.

## Two ways to test an idea

Many backtests calculate with the whole table at once. pyquant goes through it step by step:

| | The whole table at once | One event at a time |
|---|---|---|
| How it works | Columns are multiplied: signal × return | Each event is shown to the strategy, in order |
| Speed | Very fast | Slower, about 130,000 bars per second on a laptop |
| Using the future by accident | Easy, one missing `shift(1)` is enough | Hard, the future isn't there yet |
| Cash, orders that wait, partial fills | Difficult to add | Work as in reality |
| Going live later | Needs to be rewritten | A strategy already reacts to events as they come |

pyquant always does the second. It's slower, but each step is something that could really have happened.

## The loop

At its heart, a backtest is a short loop:

```{mermaid}
flowchart LR
    next(["Next event"]) --> broker["The broker<br/>fills waiting orders"]
    broker --> strategy["Your strategy<br/>sees the event"]
    strategy --> orders["It may place<br/>new orders"]
    orders -->|"they wait"| next
```

Everything else follows from this circle. Orders from one round can only fill in a later one.

## In this topic

- **[](order-of-events.md)** What comes first if several things happen at the same moment.
- **[](one-event.md)** What the broker, the exchange and your strategy do, step by step.
- **[](no-look-ahead.md)** The rule that protects you, and where it can't.

```{toctree}
:hidden:

order-of-events
one-event
no-look-ahead
```
