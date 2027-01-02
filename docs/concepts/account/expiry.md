# Expiry

Futures and options have a last day. Give it as `expiry`, and the contract ends by itself. Without an `expiry`, it never ends.

```{mermaid}
sequenceDiagram
    participant Market
    participant Broker
    participant Strategy
    Note over Market,Strategy: The last day
    Market->>Strategy: prices, you can still trade
    Note over Market,Strategy: The first event of a later day
    Market->>Broker: something arrives
    Broker->>Broker: cancel open orders of the contract
    Broker->>Broker: settle it at the last price of the last day
    Broker->>Strategy: on_fill, on_order_update ("expired")
    Broker->>Strategy: then the event itself
```

## What it pays

| Contract | Pays |
|---|---|
| A future | Its own last price |
| A call | How far the underlying is above the strike, or nothing |
| A put | How far the underlying is below the strike, or nothing |

An example for a call with a strike of 190 and a size of 100, for one contract:

| The stock ends at | The right is worth | You get |
|---|---|---|
| 196 | 6 | 600 |
| 190 | 0 | 0 |
| 180 | 0 | 0 |

There's no commission, spread or slippage, because nobody trades. The settlement still shows up as an order, with the reason `expired`.

## Three things to watch

- **Include the underlying in your stream** if you hold options. Without its prices, an option ends at its own last price, which can be old. pyquant warns you.
- **If your data stops on the last day,** there's no later event. Then the contract is settled at the end of the backtest, at the latest prices. If it has days left, the position stays open in your results.
- **New orders are rejected** once the contract is over.

The examples are in the course: [futures](../../learn/markets/futures.md) and [options](../../learn/markets/options.md).

Next: [from your account to the results](../results/index.md).
