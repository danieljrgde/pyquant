# Metrics

Each page has the formula, a picture, and how to read the number.

After a backtest, all of them are ready in the results, such as `results.sharpe_ratio`. You can also use these functions with your own numbers:

```python
import pandas as pd

from pyquant.performance import metrics

equity = pd.Series([10_000, 11_000, 9_900, 10_800])
print(f"{metrics.max_drawdown(equity):.1%}")
```

```text
-10.0%
```

```{admonition} Equity and returns
:class: tip

**Equity** is what your account is worth: 10,000, then 11,000. A **return** is the change from one period to the next, as a fraction: 0.10. Some metrics need the one, and some the other. Turn equity into returns with `equity.pct_change().dropna()`.
```

| | Metrics |
|---|---|
| [Return and risk](return-and-risk.md) | {py:func}`~pyquant.performance.metrics.total_return`, {py:func}`~pyquant.performance.metrics.cagr`, {py:func}`~pyquant.performance.metrics.volatility`, {py:func}`~pyquant.performance.metrics.drawdown`, {py:func}`~pyquant.performance.metrics.max_drawdown` |
| [Return compared with risk](return-per-risk.md) | {py:func}`~pyquant.performance.metrics.sharpe_ratio`, {py:func}`~pyquant.performance.metrics.sortino_ratio`, {py:func}`~pyquant.performance.metrics.calmar_ratio` |
| [Skill or luck](skill-or-luck.md) | {py:func}`~pyquant.performance.metrics.sharpe_tstat`, {py:func}`~pyquant.performance.metrics.sharpe_pvalue` |
| [Compared with a benchmark](benchmark.md) | {py:func}`~pyquant.performance.metrics.beta`, {py:func}`~pyquant.performance.metrics.alpha`, {py:func}`~pyquant.performance.metrics.correlation`, {py:func}`~pyquant.performance.metrics.tracking_error`, {py:func}`~pyquant.performance.metrics.information_ratio`, {py:func}`~pyquant.performance.metrics.active_returns` |
| [Closed trades](closed-trades.md) | {py:func}`~pyquant.performance.metrics.win_rate`, {py:func}`~pyquant.performance.metrics.profit_factor`, {py:func}`~pyquant.performance.metrics.expectancy` |
| [Over time](over-time.md) | {py:func}`~pyquant.performance.metrics.rolling_sharpe_ratio`, {py:func}`~pyquant.performance.metrics.rolling_volatility`, {py:func}`~pyquant.performance.metrics.rolling_max_drawdown`, {py:func}`~pyquant.performance.metrics.rolling_beta` |
| [Helpers](helpers.md) | {py:func}`~pyquant.performance.metrics.to_daily`, {py:func}`~pyquant.performance.metrics.to_returns` |

```{toctree}
:hidden:

return-and-risk
return-per-risk
skill-or-luck
benchmark
closed-trades
over-time
helpers
```
