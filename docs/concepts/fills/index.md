# Fills

Whether a strategy works often depends on small details: at which price you really get in, how much of it you get, and what that costs. These pages explain what pyquant assumes, so that you can decide whether it fits your case.

1. **[](which-price.md)** What each kind of order gets on a bar.
2. **[](price-gaps.md)** What happens when the price jumps.
3. **[](during-a-bar.md)** Why an order placed in the middle of a day has to wait.
4. **[](costs.md)** One price, worked out by hand.
5. **[](partial-fills.md)** How a large order is split.
6. **[](order-books.md)** How you wait in line.

One rule stands above all others: **if the data leaves something open, pyquant assumes the worse case for you.** A result that is a bit too bad doesn't hurt. One that is too good costs you money.

## Which rules apply

The best data decides. pyquant uses the most detailed kind that a symbol has had so far:

```{mermaid}
flowchart LR
    q{"Quotes or<br/>order books?"} -->|yes| book["Fill against<br/>what is offered"]
    q -->|no| t{"Single<br/>trades?"}
    t -->|yes| trades["Fill around<br/>each trade"]
    t -->|no| bars["Fill within<br/>the bar"]
```

| Data | Fill model |
|---|---|
| Quotes, order books | {py:class}`~pyquant.OrderBookFillModel` |
| Trades | {py:class}`~pyquant.TradeFillModel` |
| Bars | {py:class}`~pyquant.BarFillModel` |

You can also fix one. Spread, slippage and volume limit then belong to the fill model, and not to the broker:

```python
from pyquant import BarFillModel, Broker, FixedSlippage, FixedSpread

only_bars = BarFillModel(FixedSpread(0.001), FixedSlippage(0.002), volume_limit=0.02)
broker = Broker(cash=10_000, fill_model=only_bars)
```

Or [write your own](../../learn/extending/fill-rules.md).

## What is left out

- **Your orders don't move the market.** The prices after your trade are the same as without it.
- **There is no delay.** An order arrives at the exchange at once.

Both make results a little too good, especially for large orders and very fast strategies.

```{toctree}
:hidden:

which-price
price-gaps
during-a-bar
costs
partial-fills
order-books
```
