# Currencies

You live in the US, and buy a German stock. It's paid in euros. Now two things change your money: the price of the stock, and the price of the euro.

:::{dropdown} Load the prices first
```python
from sample_data import make_prices

from pyquant import Bar, EventStream, Stock

aapl = Stock(symbol="AAPL")
prices = make_prices()

stream = EventStream()
for row in prices.itertuples():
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
```
:::

## An account with two currencies

Tell the broker how much you have of each. The **first** one is your base currency, in which all results are shown:

```python
from pyquant import Backtest, Broker, Currency, FXRate, Strategy

broker = Broker(cash={Currency.USD: 5_000, Currency.EUR: 5_000}, commission=[])
```

An {py:class}`~pyquant.FXRate` event says what a currency costs. This one says that one euro costs 1.10 dollars:

```python
first_day, last_day = prices.index[0], prices.index[-1]
rate = FXRate(timestamp=first_day, base=Currency.EUR, quote=Currency.USD, rate=1.10)
```

Read it as `base / quote`, EUR/USD, just as it's written on the news.

## Trade it

The stock needs to know its currency. Everything else stays the same:

```python
sap = Stock(symbol="SAP", currency=Currency.EUR)

sap_stream = EventStream()
for row in prices.itertuples():
	sap_stream.add(
		Bar(
			instrument=sap,
			timestamp=row.Index,
			open=row.open,
			high=row.high,
			low=row.low,
			close=row.close,
			volume=row.volume,
		)
	)
sap_stream.add(rate)
sap_stream.add(FXRate(timestamp=last_day, base=Currency.EUR, quote=Currency.USD, rate=1.20))


class BuyInEuros(Strategy):
	def on_bar(self, bar: Bar) -> None:
		if not self.broker.orders:
			print(f"equity in dollars: {self.portfolio.total_equity:,.0f}")
			print(f"can spend in euros: {self.portfolio.buying_power_in(Currency.EUR):,.0f}")
			self.buy(bar.instrument, 40)


results = Backtest(BuyInEuros(), broker).run(sap_stream)
print(f"equity at the end: {results.equity_curve.iloc[-1]:,.0f}")
```

```text
equity in dollars: 10,500
can spend in euros: 5,000
equity at the end: 13,019
```

At the start, 5,000 dollars plus 5,000 euros × 1.10 make 10,500 dollars. At the end, the stock was worth more, and so was each euro.

## Rules

- **A stock is paid in its own currency.** Your dollars don't help if you have too few euros.
- **pyquant never exchanges money by itself.** With `leverage` above 1, though, the broker lends you euros against your dollars, and you pay [interest](margin.md#what-borrowing-costs) on them.
- **Results are converted** at the latest rate: equity, profits and margin.
- **A missing rate is an error.** It's never assumed to be 1. So send the first rate before you need it.

## Trade a currency itself

To bet on the euro, trade it like a stock. There's an instrument for it, {py:class}`~pyquant.ForexPair`:

```python
from pyquant import ForexPair

euro = ForexPair(symbol="EURUSD", currency=Currency.USD)
print(f"{euro.value(quantity=0.1, price=1.10):,.0f} dollars")
```

```text
11,000 dollars
```

Currencies are traded in **lots** of 100,000. So a quantity of 0.1 means 10,000 euros. Its bars have prices such as 1.10.

## Exercise

How much of the gain came from the stock, and how much from the euro? Run it again with a rate that stays at 1.10.

:::{dropdown} Solution
```python
steady = EventStream()
steady.add(event for event in sap_stream if isinstance(event, Bar))
steady.add(rate)

broker = Broker(cash={Currency.USD: 5_000, Currency.EUR: 5_000}, commission=[])
results = Backtest(BuyInEuros(), broker).run(steady)
print(f"equity at the end: {results.equity_curve.iloc[-1]:,.0f}")
```

```text
equity in dollars: 10,500
can spend in euros: 5,000
equity at the end: 12,351
```

The difference is what the euro added.
:::

## What you learned

- The first currency in `cash` is the one that results are in.
- An `FXRate` event gives the price of a currency.
- Each instrument is paid in its own currency.

Next: [earn when a price falls](short-selling.md).
