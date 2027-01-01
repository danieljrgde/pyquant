# Futures

A **future** is a contract to buy something on a fixed day at a fixed price: oil, gold, wheat, or a whole stock index. Hardly anyone wants the oil. People trade the contract, because its price moves with that of the thing itself.

It's different from a stock in three ways:

- **It has a size.** One gold contract is 100 ounces. If gold rises by 1 dollar, you gain 100.
- **You don't pay its price.** You only put down a deposit, the margin.
- **It ends.** After its last day, it's settled and gone.

## Describe the contract

The exchange publishes these numbers:

```python
from datetime import date

from pyquant import Backtest, Bar, Broker, EventStream, Future, Instrument, Strategy

gold = Future(
	symbol="GCG24",
	contract_size=100,  # one contract is 100 ounces
	initial_margin=12_000,  # per contract, to open it
	maintenance_margin=11_000,  # per contract, to keep it
	expiry=date(2024, 2, 27),  # its last day
)


def make_bar(instrument: Instrument, day: str, price: float) -> Bar:
	"""A day on which the price didn't move, to keep the example short."""
	return Bar(
		instrument=instrument,
		timestamp=day,
		open=price,
		high=price,
		low=price,
		close=price,
		volume=1e6,
	)
```

## Hold one

```python
class HoldOne(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(gold, 1)
		p, day = self.portfolio, bar.timestamp.date()
		print(f"{day}  price {bar.close:g}  cash {p.cash:,.0f}  equity {p.total_equity:,.0f}")


bars = [
	make_bar(gold, "2024-02-22", 2_020),
	make_bar(gold, "2024-02-23", 2_020),
	make_bar(gold, "2024-02-26", 2_035),
	make_bar(gold, "2024-02-27", 2_030),
	make_bar(gold, "2024-02-28", 2_050),
]
results = Backtest(HoldOne(), Broker(cash=20_000, commission=[])).run(bars)
print(results.orders_table[["side", "status", "status_reason"]].to_string(index=False))
```

```text
2024-02-22  price 2020  cash 20,000  equity 20,000
2024-02-23  price 2020  cash 20,000  equity 19,747
2024-02-26  price 2035  cash 20,000  equity 21,247
2024-02-27  price 2030  cash 20,000  equity 20,747
2024-02-28  price 2050  cash 20,747  equity 20,747
side status status_reason
 BUY FILLED           NaN
SELL FILLED       expired
```

Go through it line by line:

- With 20,000 dollars, you control gold worth 202,000.
- The cash stays the same while you hold it, because you didn't pay for it. Your gain is in the equity.
- From 23 to 26 February, gold rose by 15 dollars, and you gained 1,500.
- 27 February was the last day. The contract was settled at that day's price of 2,030. The 2,050 came too late.

You can also sell futures without holding any, even if `short_selling` is off. Nothing has to be borrowed.

## Stay invested: rolling

A contract lives for a few months. To stay in longer, you **roll**: sell the old one and buy the next. Create one `Future` per contract, each with its own symbol:

```python
march = Future(symbol="ESH24", contract_size=50, initial_margin=13_000, expiry=date(2024, 3, 15))
june = Future(symbol="ESM24", contract_size=50, initial_margin=13_000, expiry=date(2024, 6, 21))


class Roll(Strategy):
	def on_start(self) -> None:
		self.buy(march, 1)

	def on_bar(self, bar: Bar) -> None:
		held = self.portfolio.quantity_held("ESH24")
		days_left = (march.expiry - bar.timestamp.date()).days
		if bar.symbol == "ESM24" and held and days_left <= 7:
			self.sell(march, held)
			self.buy(june, held)


stream = EventStream()
for day in ("2024-03-06", "2024-03-07", "2024-03-08", "2024-03-11", "2024-03-12"):
	stream.add(make_bar(march, day, 5_100))
	stream.add(make_bar(june, day, 5_160))
broker = Broker(cash=50_000)
results = Backtest(Roll(), broker).run(stream)
print([*broker.portfolio.positions])
```

```text
['ESM24']
```

Many data providers join all contracts into one endless series. That's fine for signals, but those prices were never really traded. Test your fills with the real contracts.

## Exercise

How much would you lose if gold fell from 2,020 to 1,920 after you bought, and would you still have the contract? Use 20,000 dollars and the contract from above.

:::{dropdown} Solution
```python
class BuyOne(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			self.buy(gold, 1)


falling = [
	make_bar(gold, "2024-02-20", 2_020),
	make_bar(gold, "2024-02-21", 2_020),
	make_bar(gold, "2024-02-22", 1_920),
	make_bar(gold, "2024-02-23", 1_920),
]
results = Backtest(BuyOne(), Broker(cash=20_000, commission=[])).run(falling)
print(results.orders_table[["side", "status_reason"]].to_string(index=False, na_rep="-"))
print(f"total: {results.total_return:.0%}")
```

```text
side status_reason
 BUY             -
SELL   margin call
total: -52%
```

100 dollars per ounce are 10,000 per contract. Gold fell by 5%, and you lost half of your money. That left less than the 11,000 you need to keep the contract, so the broker closed it.
:::

## What you learned

- A future has a size, a margin and a last day.
- You don't pay its price, so the cash stays the same until it ends.
- To stay invested, roll into the next contract.

Next: [options](options.md).
