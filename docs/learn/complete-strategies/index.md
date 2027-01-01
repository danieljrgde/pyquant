# Complete strategies

Five complete strategies, from simple to advanced. They bring together what you learned in the parts before. Each is a script in the [`examples`](https://github.com/danieljrgde/pyquant/tree/main/examples) folder that runs without any data of your own:

```bash
uv run python examples/sma_crossover.py
```

| Strategy | Idea | Shows how to |
|---|---|---|
| [](sma-crossover.md) | Follow the trend | Use recent bars, hold one position |
| [](breakout.md) | Buy new highs | Use brackets, size by risk |
| [](momentum-rotation.md) | Hold the strongest | Compare several stocks, rebalance monthly |
| [](pairs-trading.md) | Bet on a distance | Sell short, use leverage |
| [](news-trading.md) | Buy after good news | Use your own events and a model |

```{warning}
These examples teach pyquant, not how to make money. Their prices are made up, and some of the strategies lose to simply holding the stocks. Don't trade them.
```

To use your own prices, replace `make_prices()` with your own table. [](../events/loading-your-prices.md) shows how.

```{toctree}
:hidden:

1. Moving average crossover <sma-crossover>
2. Breakout with a bracket <breakout>
3. Momentum rotation <momentum-rotation>
4. Pairs trading <pairs-trading>
5. News trading with a model <news-trading>
```
