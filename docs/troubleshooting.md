# Troubleshooting

## My strategy doesn't trade

First see what became of your orders:

```python
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy


class BuyTooMuch(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(bar.instrument, 500)


aapl = Stock(symbol="AAPL")
stream = EventStream()
for row in make_prices().itertuples():
	stream.add(
		Bar(
			instrument=aapl,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)

results = Backtest(BuyTooMuch(), Broker(cash=10_000)).run(stream)
print(results.orders_table[["type", "quantity", "status", "status_reason"]].to_string())
```

```text
     type  quantity    status                                                 status_reason
0  market     500.0  REJECTED  insufficient buying power: needs 49614.57 USD, 10000.00 left
```

**The table is empty.** Your strategy never placed an order. Put a `print` into `on_bar`. Common reasons:

- `on_bar` returns early, for example because `recent_bars` never has enough bars.
- Your data has trades or quotes, so `on_trade` or `on_quote` is called instead.
- The symbol's session isn't in `tradeable_sessions`.

**The orders are rejected or cancelled.** `status_reason` says why:

| Reason | Meaning | What to do |
|---|---|---|
| `insufficient buying power` | It costs more than you can spend, with your other open orders | Order less, and leave some room for costs |
| `insufficient margin` | Too little equity is free for another position | Order less, or close something first |
| `not enough to sell` | You don't hold that many | Check `quantity_held`, or allow `short_selling` |
| `can't sell options you don't hold` | That isn't supported | Only sell what you bought |
| `... isn't the instrument in your data` | Your order's instrument has the same symbol, but another type, currency, size or the like | Use `bar.instrument`, or create both the same way |
| `... has expired` | The contract no longer exists | Trade the next one |
| `the contract expired` | It ended while your order was waiting | Cancel or roll earlier |
| `expired (DAY)`, `expired (GTD)` | Its time was over | Use a longer `time_in_force` |
| `FOK: not fully fillable` | Not everything could fill at once | Order less, or use IOC |
| `IOC: no fill`, `IOC: partial fill` | The rest couldn't fill at once | Expected for this kind of order |
| `OCO: counterpart filled` | The other exit of the bracket filled | Expected |
| `bracket exit filled` | An exit filled before the entry was complete | Expected |
| `margin call` | The broker closed your position | See [](concepts/account/margin-calls.md) |

**The orders stay open.** Their price was never reached, or the bars have no volume. In the second case, pyquant logs a warning. Use `volume_limit=None` if your data has no volumes.

## Errors

| Error | Meaning |
|---|---|
| `Events must be in time order` | Add your events to an `EventStream`, which sorts them |
| `The stream has no market events` | It has no prices, or it's a generator that was already used up. An `EventStream` works for any number of runs |
| `There are two bars for AAPL` | You probably added the same bars twice, such as by running a notebook cell again. Create a new `EventStream` |
| `Some events have a time zone` | Use one for all data, or remove it with `table.tz_localize(None)` |
| `This broker was already used` | Create a new `Broker` for each run |
| `No FX rate for EUR/USD` | Send an `FXRate` before you trade or hold that currency |
| `A BookUpdate ... but there is no book to update` | Send a `BookSnapshot` first, and after each split |
| `The strategy has no broker yet` | Don't trade in `__init__`. Use `on_start` |
| `Input should be greater than 0` for a quantity | Your calculation rounded down to 0. Check it before you order |

## The result looks wrong

**It's far too good.** See [](learn/trust/common-traps.md). Most often, the data contains the future.

**A price drops by half overnight.** That's a split. Use adjusted prices, or add a `Split` event.

**The trades don't add up to the total gain.** An open position, dividends and borrowing costs aren't in the trades. See [](concepts/results/from-fills-to-trades.md#what-a-trade-doesnt-contain).

**I got a fraction of a share.** The volume limit gave you a part of a bar's volume. See [](concepts/fills/partial-fills.md).

## Seeing more

pyquant logs what it does. Margin calls and problems with your data always show up as warnings. To see every rejected or cancelled order too:

```python
import logging

logging.basicConfig()
logging.getLogger("pyquant").setLevel(logging.DEBUG)
```

To follow one order step by step, print it in `on_order_update`, as in [](concepts/time/one-event.md#see-it-for-yourself).
