import re
from collections import defaultdict
from collections.abc import Callable, Iterator
from functools import cache
from typing import Unpack

from pyquant.broker.broker import Broker
from pyquant.events import Event, Session, Split, Timer
from pyquant.market.instrument import Instrument
from pyquant.market.market import Market
from pyquant.market.order_book import BookSnapshot, BookUpdate, OrderBook
from pyquant.market.prices import Bar, Quote, Trade
from pyquant.orders import Fill, Order, OrderOptions, OrderSide, OrderUpdate
from pyquant.portfolio import Portfolio


class Strategy:
	"""Base for your strategies. Write the `on_...` methods you need, and trade from them.

	A strategy reacts to events: a new bar, a fill, a timer. In each method it can look at
	the `market` and its `portfolio`, and place orders with `buy` and `sell`. An order can
	fill only on data later than the moment it was placed, so a strategy can't use prices
	it doesn't know yet.

	Create a new strategy for each run, because what it remembers isn't reset.

	Example:
		This one buys after a day with a loss, and sells after a day with a gain. It trades
		so often that the costs eat it up:

		>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock, Strategy
		>>> from sample_data import make_prices  # made-up prices, from the examples folder
		>>> class BuyLosses(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         held = self.portfolio.quantity_held(bar.symbol)
		...         if bar.close < bar.open and not held:
		...             self.buy(bar.instrument, 50)
		...         elif bar.close > bar.open and held:
		...             self.sell(bar.instrument, held)
		>>> aapl = Stock(symbol="AAPL")
		>>> stream = EventStream()
		>>> for row in make_prices().itertuples():
		...     stream.add(
		...         Bar(
		...             instrument=aapl,
		...             timestamp=row.Index,
		...             open=row.open,
		...             high=row.high,
		...             low=row.low,
		...             close=row.close,
		...             volume=row.volume,
		...         )
		...     )
		>>> Backtest(BuyLosses(), Broker(cash=10_000)).run(stream)
		BacktestResults(total_return=-27.43%, sharpe_ratio=-0.78, max_drawdown=-34.16%, closed_trades=187)
	"""

	#: The sessions whose market data you want to see, only regular hours by default. Symbols
	#: without any `SessionChange` are always shown.
	tradeable_sessions: frozenset[Session] = frozenset({Session.REGULAR})

	_broker: Broker | None = None
	_shown_bars: defaultdict[str, list[Bar]]  # by symbol, oldest first

	@property
	def broker(self) -> Broker:
		"""Your account at the broker, with all orders and fills.

		It's there from `on_start()` onwards, so you can't use it in `__init__`.
		"""
		if self._broker is None:
			raise RuntimeError("The strategy has no broker yet. Use it from on_start() onwards.")
		return self._broker

	@property
	def portfolio(self) -> Portfolio:
		"""What you own right now: cash, positions and what you can still spend."""
		return self.broker.portfolio

	@property
	def market(self) -> Market:
		"""The latest known state of the market: prices, quotes and order books by symbol."""
		return self.broker.market

	# --- METHODS YOU WRITE ---

	def on_start(self) -> None:
		"""Called once, before the first event.

		Use it to prepare what needs the broker. There are no prices yet, so the cost of an
		order placed here is only checked when it fills.
		"""

	def on_end(self) -> None:
		"""Called once, after the last event. Orders placed here never fill."""

	def on_bar(self, bar: Bar) -> None:
		"""Called for every bar, once its period is over.

		Orders you place here fill at the open of the next bar at the earliest.

		Args:
			bar: The bar that just ended. If you have several symbols, the others may
				still show their previous price. Use `on_timer()` to compare them.
		"""

	def on_trade(self, trade: Trade) -> None:
		"""Called when others traded.

		Args:
			trade: What was traded, and at what price. Your own trades come to `on_fill()`.
		"""

	def on_quote(self, quote: Quote) -> None:
		"""Called when the best bid or ask changed.

		Args:
			quote: The new best prices and their sizes.
		"""

	def on_timer(self, timer: Timer) -> None:
		"""Called at the moments you chose, after all market data of that moment.

		This is the place to compare several symbols, because all their prices are in.

		Args:
			timer: The `Timer` from your stream.
		"""

	def on_book(self, book: OrderBook) -> None:
		"""Called when the order book changed.

		Args:
			book: The live book after the change. It's always the same object, so copy the
				numbers you want to remember.
		"""

	def on_fill(self, fill: Fill) -> None:
		"""Called when all or part of an order was filled. The portfolio already has it.

		Args:
			fill: What you got, at what price and for what commission.
		"""

	def on_order_update(self, update: OrderUpdate) -> None:
		"""Called when an order was filled (even partly), rejected or cancelled.

		Args:
			update: How the order stands now. Its `reason` says why it was refused or stopped.
		"""

	def on_event(self, event: Event) -> None:
		"""Called for every event that has no method of its own in your strategy.

		To give an event its own method, name it after the class. This works for your own
		events too: `News` arrives in `on_news()`, `Dividend` in `on_dividend()`, and `FXRate`
		in `on_fx_rate()`.

		Args:
			event: Any event you didn't write a method for.

		Example:
			>>> from pyquant import Event, Stock, Strategy
			>>> class News(Event):
			...     symbol: str
			...     headline: str
			>>> class BuyRecords(Strategy):
			...     def on_news(self, news: News) -> None:
			...         if "record" in news.headline:
			...             self.buy(Stock(symbol=news.symbol), 10)
		"""

	# --- METHODS YOU CALL ---

	def buy(
		self, instrument: Instrument, quantity: float, **options: Unpack[OrderOptions]
	) -> Order:
		"""Place a buy order. It's a market order, unless you add prices.

		If you're short, this closes the short first. If the order costs more than your
		buying power, it's rejected at once.

		Args:
			instrument: What to buy, usually `bar.instrument`.
			quantity: How many shares, contracts, coins or lots. Always positive.
			**options: The fields of `OrderOptions`, such as `limit_price` or `stop_loss`.

		Returns:
			The order. It keeps up with what happens, so you can check its `status` later.

		Example:
			>>> from pyquant import Bar, Strategy
			>>> class MyStrategy(Strategy):
			...     def on_bar(self, bar: Bar) -> None:
			...         self.buy(bar.instrument, 10)  # at market
			...         self.buy(bar.instrument, 10, limit_price=98)  # at 98 or cheaper
			...         # With exits:
			...         self.buy(bar.instrument, 10, take_profit=110, stop_loss=95)
		"""
		return self._place(OrderSide.BUY, instrument, quantity, options)

	def sell(
		self, instrument: Instrument, quantity: float, **options: Unpack[OrderOptions]
	) -> Order:
		"""Place a sell order. It's a market order, unless you add prices.

		If you sell more than you hold, the rest opens a short. That needs
		`Broker(short_selling=True)`, except for futures.

		Args:
			instrument: What to sell.
			quantity: How many shares, contracts, coins or lots. Always positive.
			**options: The fields of `OrderOptions`, such as `stop_price` or `trail_pct`.

		Returns:
			The order. It keeps up with what happens, so you can check its `status` later.

		Example:
			>>> from pyquant import Bar, Strategy
			>>> class MyStrategy(Strategy):
			...     def on_bar(self, bar: Bar) -> None:
			...         self.sell(bar.instrument, 10)  # at market
			...         self.sell(bar.instrument, 10, stop_price=95)  # once it falls to 95
			...         # Once it falls 5% from its best:
			...         self.sell(bar.instrument, 10, trail_pct=0.05)
		"""
		return self._place(OrderSide.SELL, instrument, quantity, options)

	def cancel(self, order: Order) -> None:
		"""Cancel what is left of an order. Does nothing if it's already closed.

		Args:
			order: An order you got from `buy()`, `sell()` or `broker.open_orders()`.
		"""
		self.broker.cancel_order(order)

	def recent_bars(self, symbol: str, count: int) -> list[Bar]:
		"""Return the last bars that `on_bar()` got for a symbol.

		There are fewer than `count` at the start, so check the length before you use them.
		After a split, older bars are shown in new shares, so that prices stay comparable.

		Args:
			symbol: The symbol, such as `bar.symbol`.
			count: How many bars you want.

		Returns:
			The bars, oldest first. In `on_bar()`, the current bar is the last one.

		Raises:
			ValueError: If `count` is less than 1.

		Example:
			The average close of the last 20 days:

			>>> from pyquant import Bar, Strategy
			>>> class MyStrategy(Strategy):
			...     def on_bar(self, bar: Bar) -> None:
			...         recent = self.recent_bars(bar.symbol, 20)
			...         if len(recent) == 20:
			...             average = sum(b.close for b in recent) / 20
		"""
		if count < 1:
			raise ValueError(f"count must be at least 1, not {count}.")
		return self._shown_bars[symbol][-count:]

	# --- ENGINE-FACING ---

	def connect(self, broker: Broker) -> None:
		"""Get ready for a run. Refuses on_ methods that no event would ever call."""
		# Not when the class is written, because its events may be defined further down
		known = {name for name in dir(Strategy) if name.startswith("on_")}
		known |= {_method_name(kind) for kind in _list_subclasses(Event)}
		known -= {_method_name(BookSnapshot), _method_name(BookUpdate)}  # they call on_book()
		unknown = {name for name in dir(self) if name.startswith("on_")} - known
		if unknown:
			raise TypeError(
				f"{type(self).__name__} has methods that would never run: "
				f"{', '.join(sorted(unknown))}. A method is named after the class of its event, "
				f"such as on_news for News. Known are: {', '.join(sorted(known))}."
			)
		self._broker = broker
		self._shown_bars = defaultdict(list)

	def dispatch(self, event: Event) -> None:
		"""Pass an event to the method that is meant for it."""
		match event:
			case BookSnapshot() | BookUpdate():
				self.on_book(self.market.books[event.symbol])
				return
			case Bar():
				self._shown_bars[event.symbol].append(event)
			case Split():
				bars = self._shown_bars[event.symbol]
				self._shown_bars[event.symbol] = [bar.in_new_shares(event.ratio) for bar in bars]
			case _:
				pass
		self._find_method(type(event))(event)

	def _find_method(self, kind: type[Event]) -> Callable[[Event], None]:
		"""Return the method for a kind of event, or else the one for what it inherits from."""
		names = [_method_name(parent) for parent in kind.__mro__]  # the one for Event is on_event
		return next(getattr(self, name) for name in names if hasattr(self, name))

	def _place(
		self, side: OrderSide, instrument: Instrument, quantity: float, options: OrderOptions
	) -> Order:
		order = Order(instrument=instrument, side=side, quantity=quantity, **options)
		self.broker.place_order(order)
		return order


@cache
def _method_name(kind: type) -> str:
	"""Return the strategy method for a class of events: on_fx_rate for FXRate."""
	words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", kind.__name__)
	return f"on_{words.lower()}"


def _list_subclasses(kind: type) -> Iterator[type]:
	"""Go through all classes that inherit from this one, directly or not."""
	for child in kind.__subclasses__():
		yield child
		yield from _list_subclasses(child)
