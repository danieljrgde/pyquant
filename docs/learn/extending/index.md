# Making it your own

pyquant has sensible rules for costs, fills and instruments. If yours are different, you can replace each of them with a small class of your own. Everything else keeps working.

1. **[](costs.md)** You charge what your broker charges.
2. **[](fill-rules.md)** You decide when and how orders fill.
3. **[](instruments.md)** You trade something that pyquant doesn't know yet.
4. **[](large-files.md)** You read files that don't fit into memory.

| To change | Write a subclass of | With this method |
|---|---|---|
| What the broker charges | {py:class}`~pyquant.Commission` | `calculate` |
| The distance between bid and ask | {py:class}`~pyquant.Spread` | `get_bid_ask` |
| How much worse you trade | {py:class}`~pyquant.Slippage` | `apply` |
| When and how orders fill | {py:class}`~pyquant.FillModel` | `find_fills` |
| What you can trade | {py:class}`~pyquant.Instrument` | Depends |
| What can happen | {py:class}`~pyquant.Event`, see [Part 1](../events/your-own-events.md) | Just its facts |

```{toctree}
:hidden:

1. Commissions and costs <costs>
2. Fill rules <fill-rules>
3. Instruments <instruments>
4. Very large files <large-files>
```
