# Results

After the last event, all pyquant has are three lists: your orders, your fills, and your equity at each moment. Everything else is calculated from them.

```{mermaid}
flowchart LR
    fills[["Fills"]] --> trades["Closed trades"]
    trades --> tradenumbers["win_rate, profit_factor,<br/>expectancy"]
    curve[["Equity at<br/>each moment"]] --> total["total_return,<br/>max_drawdown"]
    curve --> daily["Equity at the<br/>end of each day"]
    daily --> returns["Daily returns"]
    returns --> yearly["volatility, sharpe_ratio,<br/>alpha, beta ..."]
```

1. **[](from-fills-to-trades.md)** When a trade begins and ends, and what it earned.
2. **[](from-equity-to-sharpe.md)** From your daily equity to a Sharpe ratio, by hand.
3. **[](was-it-luck.md)** How sure you can be.

```{toctree}
:hidden:

from-fills-to-trades
from-equity-to-sharpe
was-it-luck
```
