# Options

An **option** is a right that you can buy:

- A **call** is the right to *buy* a stock at a fixed price, until a fixed day.
- A **put** is the right to *sell* it.

The fixed price is the **strike**. If you have a call with a strike of 190, and the stock rises to 196, your right is worth 6 dollars. If the stock ends at 180, nobody needs your right, and it's worth nothing.

```{eval-rst}
.. plot:: figures/mechanics.py option_payoff
   :alt: The profit of a call and a put with strike 100 that cost 5. The call gains when the price ends above 105, the put when it ends below 95. Neither can lose more than 5.
```

The most you can lose is what you paid, here 5 dollars.

## Describe the option

```python
from datetime import date

from pyquant import Backtest, Bar, Broker, Instrument, Option, OptionType, Stock, Strategy

aapl = Stock(symbol="AAPL")
call = Option(
	symbol="AAPL240119C190",
	underlying="AAPL",  # what it's on
	strike=190,
	option_type=OptionType.CALL,
	contract_size=100,  # one contract covers 100 shares
	expiry=date(2024, 1, 19),
)
```

Prices are per share. At 3.50, one contract costs 350 dollars.

## Buy a call

```python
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


class BuyCall(Strategy):
	def on_start(self) -> None:
		self.buy(call, 2)


def events(last_price: float) -> list[Bar]:
	return [
		make_bar(call, "2024-01-10", 3.50),
		make_bar(aapl, "2024-01-10", 186),
		make_bar(aapl, "2024-01-19", last_price),  # the last day
		make_bar(aapl, "2024-01-22", 180),
	]


results = Backtest(BuyCall(), Broker(cash=10_000, commission=[])).run(events(196))
columns = ["symbol", "entry_price", "exit_price", "pnl"]
print(results.trades_table[columns].round(2).to_string(index=False))
```

```text
        symbol  entry_price  exit_price    pnl
AAPL240119C190          3.5         6.0 499.12
```

On the last day, the stock was worth 196, so the right to buy it for 190 was worth 6. Each contract paid 600, for the 350 it cost.

## Good to know

- **Put both into your stream:** the option with its own prices, and the stock. pyquant doesn't calculate option prices, and needs the price of the stock for the last day.
- **You pay the full price.** Brokers don't lend money for options.
- **You can only sell options that you hold.** Selling others is possible in reality, but the margin is complicated and the possible loss huge.
- **You always get cash.** Real options on stocks deliver shares instead, and can be used before the last day. Neither is part of pyquant.
- **Use prices that already include splits.** A `Split` event doesn't change the strike.

[](../../concepts/account/expiry.md) explains what exactly happens on the last day.

## Exercise

What do you make if the stock ends at 192? And at 185?

:::{dropdown} Solution
```python
for price in (192, 185):
	results = Backtest(BuyCall(), Broker(cash=10_000, commission=[])).run(events(price))
	print(price, f"{results.trades_table['pnl'].iloc[0]:,.0f}")
```

```text
192 -301
185 -701
```

At 192, you were right that the stock would rise above the strike, and still lost money. The right was worth 2, but it had cost 3.50.
:::

## What you learned

- A call gains when the price rises, a put when it falls.
- You can't lose more than you paid.
- Keep the stock in your stream, so that the option can be settled.

Next: [look into the order book](order-books.md).
