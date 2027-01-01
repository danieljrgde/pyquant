# Trading in ten minutes

This page explains the ideas behind pyquant for people who program but don't trade. Each part ends with where you meet the idea in the code.

## Prices: there are two

A stock has no single price. At any moment, some people offer to sell and others offer to buy:

| | Price | Shares |
|---|---|---|
| Cheapest offer to sell, the **ask** | 100.10 | 300 |
| Highest offer to buy, the **bid** | 100.00 | 500 |

If you want to buy now, you pay the ask. If you want to sell now, you get the bid. The difference is the **spread**. Buy one share and sell it at once, and you lose the spread.

All waiting offers together are the **order book**.

*In pyquant:* a `Quote` holds the best bid and ask, and an `OrderBook` all of them. Most data has neither, so the broker's `spread` setting estimates them.

## Bars: prices in short form

A stock can trade millions of times per day. A **bar** sums up a period with five numbers: the first price (open), the highest, the lowest, the last (close), and how many shares were traded (volume).

A bar doesn't say in which order things happened. If a day has a high of 105 and a low of 95, you can't know which came first. A backtest has to make a careful assumption there.

*In pyquant:* `Bar`, for any period from seconds to months.

## Orders: how you ask for a trade

- A **market order** says "now, at whatever price". You surely get it, but don't know the price.
- A **limit order** says "at 98 or better". You know the price, but may never get it.
- A **stop order** says "at market, once the price reaches 95". It's mostly used to get out before a loss grows.

When a trade happens, your order is **filled**. A large order can fill in parts.

*In pyquant:* `self.buy(stock, 10)`, with `limit_price=98` or `stop_price=95`. See [](../learn/orders/index.md).

## Costs: why most ideas fail

Each trade costs you three times:

1. **Commission** is what the broker charges.
2. **Spread**: you buy at the higher price and sell at the lower one.
3. **Slippage**: the price moves against you while you trade, more so if your order is large.

Together this might be 0.2% per trade. A strategy that trades every day pays that some 250 times per year.

*In pyquant:* `commission`, `spread` and `slippage` of the `Broker`. All three are on by default.

## Long and short

Buying something to sell it later at a higher price is being **long**. It's what most people do.

You can also gain when a price falls. You borrow a share, sell it for 100, buy one back later for 80, and return it. You keep 20. This is being **short**.

A long can lose what you paid. A short can lose more, because a price can rise without limit.

*In pyquant:* `Broker(short_selling=True)`, and then `self.sell(...)` without holding any. A short has a negative quantity.

## Borrowing: leverage and margin

With 10,000 dollars and a **leverage** of 2, the broker lets you buy for 20,000. Gains double, and so do losses.

The broker wants to be sure you can pay. It sets aside part of your money for each position, the **margin**. If your account falls too low, it sells your positions without asking. This is a **margin call**, and it usually comes at the worst moment.

*In pyquant:* `Broker(leverage=2)`. See [](../learn/markets/margin.md).

## What your account is worth

- **Cash** is the money in the account. It's negative if you borrowed.
- A **position** is what you hold of one thing.
- **Equity** is cash plus the value of all positions. It's what you would have after selling everything, before costs.

You can have no cash and a lot of equity, or the other way round. When people say that a strategy made 20%, they mean its equity.

*In pyquant:* `self.portfolio.cash`, `.positions` and `.total_equity`.

## Futures and options

Both are contracts about something else, the **underlying**, and both end on a fixed day, the **expiry**.

- A **future** obliges you to buy or sell later at a price agreed today. You don't pay for it now, but set margin aside, and you gain or lose with every price change.
- An **option** gives you the right to buy (a **call**) or sell (a **put**) at a fixed price, the **strike**. You pay for that right. If it isn't worth using at the end, you lose what you paid, but never more.

*In pyquant:* `Future` and `Option`. See [](../learn/markets/futures.md).

## Judging a strategy

The return alone isn't enough. These three questions matter just as much:

- **How bad did it get?** The **drawdown** is the fall from the highest point so far. After a loss of 50%, you need a gain of 100% to be back.
- **How bumpy was the way?** The **Sharpe ratio** divides the return by how much it varied. Higher is better.
- **Was it better than doing nothing?** Compare it with a **benchmark**, such as an index fund.

*In pyquant:* `results.max_drawdown`, `results.sharpe_ratio`, and the `benchmark` of `Backtest.run`. See [](../learn/first-strategy/reading-the-results.md).

Now write [your first backtest](first-backtest.md).
