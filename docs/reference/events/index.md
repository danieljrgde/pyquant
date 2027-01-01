# Events

Everything that can happen in a backtest. You create these and add them to an {py:class}`~pyquant.EventStream`.

| | What it holds |
|---|---|
| [Prices](prices.md) | {py:class}`~pyquant.Bar`, {py:class}`~pyquant.Trade`, {py:class}`~pyquant.Quote` |
| [Order books](order-books.md) | {py:class}`~pyquant.BookSnapshot`, {py:class}`~pyquant.BookUpdate`, {py:class}`~pyquant.BookLevel` |
| [Splits and dividends](splits-and-dividends.md) | {py:class}`~pyquant.Split`, {py:class}`~pyquant.Dividend` |
| [Exchange rates](exchange-rates.md) | {py:class}`~pyquant.FXRate` |
| [Timers and trading sessions](timers-and-sessions.md) | {py:class}`~pyquant.Timer`, {py:class}`~pyquant.SessionChange`, {py:class}`~pyquant.Session` |
| [Base classes](your-own-events.md) | {py:class}`~pyquant.Event`, {py:class}`~pyquant.MarketEvent` |

Your broker makes two more kinds of events, {py:class}`~pyquant.Fill` and {py:class}`~pyquant.OrderUpdate`. They're listed with the [orders](../orders.md).

```{toctree}
:hidden:

prices
order-books
splits-and-dividends
exchange-rates
timers-and-sessions
your-own-events
```
