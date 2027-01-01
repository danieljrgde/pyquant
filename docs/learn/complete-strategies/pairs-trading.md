# Pairs trading

**The idea:** two related companies, such as two large oil producers, usually rise and fall together. When one becomes unusually expensive compared to the other, sell it short and buy the other. When the distance is normal again, close both.

You bet on the **distance** between two prices. Whether the market rises or falls hardly matters.

```{literalinclude} ../../../examples/pairs_trading.py
:language: python
:start-at: "class PairsTrading"
:end-before: "def make_related_prices"
```

## How it works

- `distances` is the logarithm of the price ratio for each of the last 60 days. It's 0 when both cost the same, and moves equally far in both directions.
- `how_unusual` is a z-score: how many standard deviations today's distance is from its average. Beyond 2, it's rare.
- `_open` puts the same amount of money on both sides. If both stocks fall by 10%, the short gains what the other loses.
- `_close` looks at what is held on each side: sell the long one, and buy back the short one.

The account needs two settings. `short_selling` allows the short side. `leverage=2` is needed because both sides together are worth 1.8 times the equity:

```python
import pairs_trading
from sample_data import make_prices

from pyquant import Backtest, Bar, Broker, EventStream, Stock, Timer

prices = make_prices(seed=2)
related = pairs_trading.make_related_prices(prices)

stream = EventStream()
for symbol, table in (("FIRST", prices), ("SECOND", related)):
	for row in table.itertuples():
		stream.add(
			Bar(
				instrument=Stock(symbol=symbol),
				timestamp=row.Index,
				open=row.open,
				high=row.high,
				low=row.low,
				close=row.close,
				volume=row.volume,
			)
		)
stream.add(Timer(timestamp=day) for day in prices.index)

broker = Broker(cash=100_000, short_selling=True, leverage=2)
strategy = pairs_trading.PairsTrading("FIRST", "SECOND")
results = Backtest(strategy, broker).run(stream, prices["close"])

print(results)
print(f"beta {results.beta:.2f}")
print(f"borrowing cost {broker.portfolio.borrowing_costs:,.0f}")
```

```text
BacktestResults(total_return=27.76%, sharpe_ratio=0.90, max_drawdown=-7.82%, closed_trades=26)
beta 0.01
borrowing cost 810
```

```{eval-rst}
.. plot:: figures/results.py pairs_trading
   :alt: Above, two prices that move together and fall in the end. Below, the growth of the strategy, which reaches about 28 percent.
```

Both stocks lost about 20%, and the strategy still gained. Its beta is close to 0, so it hardly depends on the market.

That worked because the second price was **made** to return to the first. In reality, two companies can drift apart for good, for example when one of them loses an important product. Then both sides lose, and with leverage, they lose fast.

## Things to try

- Add a stop: close both when the distance grows beyond 4 instead of shrinking.
- Double the `borrow_fee`. How much of the profit is left?
- Test real pairs, and choose them on older data than you test on.
