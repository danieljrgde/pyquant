# Glossary

The words of trading, in plain language. Where pyquant uses them, the name in the code follows.

:::{glossary}
alpha
  Return that can't be explained by the market as a whole. `results.alpha`

ask
  The lowest price at which someone offers to sell. If you buy at market, you pay it. `Quote.ask`

bar
  A summary of a period, such as a day: first, highest, lowest and last price, and the volume. `Bar`

base currency
  The currency in which your account reports everything. `Broker(base_currency=...)`

benchmark
  What you compare a strategy with, such as an index or simply holding the stock. `Backtest.run(benchmark=...)`

beta
  How much something moves when the market moves by 1. A beta of 0.5 means half as much. `results.beta`

bid
  The highest price at which someone offers to buy. If you sell at market, you get it. `Quote.bid`

bracket
  An order that brings its own exits: a take-profit, a stop-loss, or both. `buy(..., take_profit=..., stop_loss=...)`

buying power
  The most you can buy for right now, with your cash and what you may borrow. `portfolio.buying_power`

call
  An option that gives the right to buy at a fixed price. `OptionType.CALL`

commission
  What the broker charges for a trade. `Commission`

contract size
  How much of the underlying one contract covers, such as 100 shares or 1,000 barrels. `Future.contract_size`

dividend
  Money that a company pays to its shareholders. `Dividend`

drawdown
  How far your equity is below its highest point so far. `results.max_drawdown`

equity
  What your account is worth: cash plus the value of all positions. `portfolio.total_equity`

expiry
  The last day of a future or an option. `Derivative.expiry`

fill
  All or part of an order that was carried out, at one price. `Fill`

future
  A contract to buy or sell something later at a price agreed today. `Future`

instrument
  Anything you can trade: a stock, a fund, a currency pair, a contract. `Instrument`

leverage
  Trading with more money than you have. With a leverage of 2, gains and losses double. `Broker(leverage=...)`

limit order
  An order that fills only at a certain price or a better one. `buy(..., limit_price=...)`

liquidity
  How easily something can be traded without moving its price. Large stocks have a lot of it, small ones little.

long
  Owning something, so that you gain when its price rises. The opposite of short.

look-ahead bias
  The mistake of using information in a backtest that wasn't known yet at that time.

margin
  The part of your equity that the broker sets aside for a position. `portfolio.margin_used`

margin call
  When your equity gets too low for your positions, and the broker closes them.

market order
  An order that fills at once, at whatever price there is. `buy(...)` without prices

option
  The right, but not the duty, to buy or sell something at a fixed price until a certain day. `Option`

order book
  All waiting offers to buy and to sell, sorted by price. `OrderBook`

overfitting
  Adjusting a strategy so well to past data that it only works there.

P&L
  Profit and loss. `ClosedTrade.pnl`

position
  What you hold of one instrument. `Position`

put
  An option that gives the right to sell at a fixed price. `OptionType.PUT`

quote
  The best bid and the best ask at one moment. `Quote`

rebalancing
  Buying and selling until each position has the share of your money that you want.

Sharpe ratio
  Return compared to how much it varied. The most used number to compare strategies. `results.sharpe_ratio`

short
  Having sold something you borrowed, so that you gain when its price falls. `Broker(short_selling=True)`

slippage
  The difference between the price you expected and the one you got. `Slippage`

split
  A company replaces each share by several, each worth less. Nobody gains or loses. `Split`

spread
  The difference between ask and bid. Whoever buys and sells at once loses it. `Spread`

stop order
  An order that waits until the market reaches a price, and then becomes a market order. `buy(..., stop_price=...)`

stop-loss
  An exit that limits a loss. `buy(..., stop_loss=...)`

strike
  The fixed price in an option. `Option.strike`

survivorship bias
  The mistake of testing only on companies that still exist.

take-profit
  An exit that secures a gain. `buy(..., take_profit=...)`

time in force
  How long an order waits before it's cancelled. `TimeInForce`

trailing stop
  A stop order that follows the price while it moves in your favor. `sell(..., trail_pct=...)`

underlying
  What a future or an option is about. `Option.underlying`

volatility
  How strongly a price moves up and down. `results.volatility`

volume
  How many shares or contracts were traded in a period. `Bar.volume`
:::
