# Orders placed during a bar

Usually, you place an order after a bar, and the next one fills it. But a timer or news can come in the **middle** of a bar. Then part of that bar is already over, and its data doesn't say which part.

```{eval-rst}
.. plot:: figures/timeline.py running_bar
   :alt: The price of one day with news in the middle. The low of the day came before the news, and the order can only fill after it.
```

Look at the lowest price of the day. If it came before the news, you couldn't have bought there. A bar doesn't tell you, so pyquant doesn't use it.

## The rule

For the bar that's running when you place the order, **only its close counts**. The close is the one price that surely came after your order.

| Order placed during a bar | On this bar |
|---|---|
| Market | Fills at the close |
| Limit | Fills if the close is at the limit or better |
| Stop | Fills if the close is beyond the stop |

From the next bar on, the normal rules apply again.

## How pyquant knows

It can only see timestamps. So it assumes that a bar starts when the one before it ended:

| The bars are stamped | Your order is from | On the next bar |
|---|---|---|
| 15:00 and 16:00 | 15:00, in `on_bar` | The whole bar counts |
| 15:00 and 16:00 | 15:20, on news | Only the close counts |
| 23:00 and 00:00 | 23:20, on news | Only the close counts |
| With a date only, like 2 and 3 January | 2 January, at any time | The whole day counts |

A date alone is the same as midnight. So a bar at midnight counts as a whole day only if the one before it was at midnight too, or if there was none.

So stamp bars that are shorter than a day with their **end**. [](../time/no-look-ahead.md) plays such a day in code, and shows what goes wrong with the start.

For daily bars and news in the evening, all this doesn't matter. The day is over, and the next bar fills the order at its open.

Next: [what a trade costs](costs.md).
