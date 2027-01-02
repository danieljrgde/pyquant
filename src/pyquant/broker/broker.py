import logging
from collections import deque
from collections.abc import Mapping, Sequence
from datetime import date, timedelta

from pandas import Timestamp

from pyquant.broker.bracket import Bracket
from pyquant.broker.commission import Commission, PercentageCommission
from pyquant.events import Dividend, Event, FXRate, Split
from pyquant.exchange.costs import FixedSlippage, FixedSpread, Slippage, Spread
from pyquant.exchange.exchange import Exchange
from pyquant.exchange.fill_models import DEFAULT_VOLUME_LIMIT, AutomaticFillModel, FillModel
from pyquant.market.instrument import Currency, Option
from pyquant.market.market import Market
from pyquant.market.prices import MarketEvent
from pyquant.orders import Fill, Order, OrderSide, OrderStatus, OrderType, OrderUpdate
from pyquant.portfolio import ExpectedChange, Portfolio, Position

logger = logging.getLogger(__name__)

# Not zero, so that trading is never free by accident
DEFAULT_COMMISSION = PercentageCommission()
DEFAULT_SPREAD = FixedSpread()
DEFAULT_SLIPPAGE = FixedSlippage()
DEFAULT_INTEREST_RATE = 0.06
DEFAULT_BORROW_FEE = 0.01

CANCELLED_BY_STRATEGY = "cancelled by the strategy"


class Broker:
	"""Your account at a simulated broker. It holds your money and trades for you.

	It checks buying power and margin, sends orders to a simulated exchange, charges
	commission and records what you own. If your equity gets too low, it closes positions.

	You create it with your starting money and the rules of your account. In a strategy, you
	get it as `self.broker`.

	Args:
		cash: An amount in the base currency, or an amount for each currency.
		commission: What the broker charges, 0.1% of the value by default. Several are
			added up, and `[]` is free.
		spread: Estimates bid and ask, for data without quotes. 0.05% by default.
		slippage: How much worse than bid and ask you trade, for data without quotes.
			0.1% by default.
		volume_limit: The share of the volume of a bar or trade that your orders can get.
			0.1 is 10%, and None is no limit.
		leverage: How many times your equity you can invest, long and short together. 1 means
			no borrowing.
		short_selling: Whether you can sell stocks and other assets you don't hold.
		interest_rate: Yearly cost of borrowed money. 0.06 is 6%.
		borrow_fee: Yearly cost of the shares you borrow to sell short. 0.01 is 1%.
		base_currency: What results are in. By default the first in `cash`, or US dollars.
		fill_model: Replaces how orders fill, including spread, slippage and volume
			limit. By default, orders fill on the most detailed data each symbol has.

	Raises:
		ValueError: If a fill model comes with settings that it would ignore.

	Example:
		An account with the default costs:

		>>> from pyquant import Broker
		>>> broker = Broker(cash=10_000)

		One with a flat fee, that can borrow money and sell short:

		>>> from pyquant import FixedCommission
		>>> broker = Broker(
		...     cash=10_000, commission=FixedCommission(1.0), leverage=2, short_selling=True
		... )
		>>> broker.portfolio.buying_power
		20000.0

		One with two currencies, for data that includes an `FXRate`:

		>>> from pyquant import Currency
		>>> broker = Broker(cash={Currency.USD: 5_000, Currency.EUR: 5_000})
	"""

	def __init__(
		self,
		cash: float | Mapping[Currency, float],
		*,
		commission: Commission | Sequence[Commission] = DEFAULT_COMMISSION,
		spread: Spread = DEFAULT_SPREAD,
		slippage: Slippage = DEFAULT_SLIPPAGE,
		volume_limit: float | None = DEFAULT_VOLUME_LIMIT,
		leverage: float = 1.0,
		short_selling: bool = False,
		interest_rate: float = DEFAULT_INTEREST_RATE,
		borrow_fee: float = DEFAULT_BORROW_FEE,
		base_currency: Currency | None = None,
		fill_model: FillModel | None = None,
	) -> None:
		if fill_model is None:
			fill_model = AutomaticFillModel(spread, slippage, volume_limit=volume_limit)
		elif (
			spread is not DEFAULT_SPREAD
			or slippage is not DEFAULT_SLIPPAGE
			or volume_limit != DEFAULT_VOLUME_LIMIT
		):
			raise ValueError(
				"Give spread, slippage and volume_limit to the fill model, not to the broker."
			)
		#: What you own: cash, positions and what you can still spend
		self.portfolio: Portfolio = Portfolio(
			cash,
			base_currency=base_currency,
			leverage=leverage,
			short_selling=short_selling,
			interest_rate=interest_rate,
			borrow_fee=borrow_fee,
		)
		#: What it charges for each trade, added up
		self.commissions: list[Commission] = (
			[commission] if isinstance(commission, Commission) else [*commission]
		)
		self._exchange = Exchange(fill_model)

		# Records
		self.orders: list[Order] = []  #: every order so far, also rejected ones
		self.fills: list[Fill] = []  #: every fill so far

		# State
		self.now: Timestamp | None = None  #: time of the current event; None before the first
		self._today: date | None = None
		self._expected: ExpectedChange | None = None  # from the open orders, if known
		self._brackets: dict[str, Bracket] = {}  # by order id of the entry
		self._priced_symbols: set[str] = set()  # those with a market event at this moment
		self._to_cancel: dict[str, Order] = {}  # by order id, until this moment is over
		self._starting_equity: float | None = None  # known once the first price arrives
		self._closing_orders: list[Order] = []  # placed by margin calls
		self._new_fills: list[Fill] = []  # not reported yet
		self._changed_orders: dict[str, Order] = {}  # by order id, not reported yet

	# --- STRATEGY-FACING ---

	@property
	def market(self) -> Market:
		"""The latest known state of the market: prices, quotes and order books."""
		return self._exchange.market

	def estimate_commission(self, order: Order, price: float) -> float:
		"""Return what it would cost in commission to fill a whole order.

		Args:
			order: The order. You don't have to place it.
			price: The price to assume.

		Returns:
			The commission, in the currency of the instrument.

		Example:
			>>> from pyquant import Broker, Order, OrderSide, Stock
			>>> order = Order(instrument=Stock(symbol="AAPL"), side=OrderSide.BUY, quantity=10)
			>>> Broker(cash=10_000).estimate_commission(order, price=200)
			2.0
		"""
		return sum(c.calculate(order, price) for c in self.commissions)

	def open_orders(self, symbol: str | None = None) -> list[Order]:
		"""Return the orders that are still waiting, without those you're cancelling.

		Args:
			symbol: Only those for this symbol. All by default.

		Returns:
			The orders, oldest first.

		Example:
			Cancel everything that waits for a symbol:

			>>> from pyquant import Bar, Strategy
			>>> class MyStrategy(Strategy):
			...     def on_bar(self, bar: Bar) -> None:
			...         for order in self.broker.open_orders("AAPL"):
			...             self.cancel(order)
		"""
		open_orders = self._exchange.open_orders(symbol)
		return [order for order in open_orders if order.order_id not in self._to_cancel]

	def place_order(self, order: Order) -> None:
		"""Send an order to the exchange. Later events can fill it.

		An order is rejected at once if its contract has expired, if its instrument isn't the
		one in your data, or if it's a buy that costs more than the buying power left. The
		order's status says so, and the strategy gets an `OrderUpdate`.

		Args:
			order: The order. In a strategy, `self.buy()` and `self.sell()` are shorter.

		Raises:
			ValueError: If the order was already placed.
		"""
		if order.status != OrderStatus.PENDING:
			raise ValueError(
				f"Order {order.order_id} was already placed. Create a new order instead."
			)
		reason = (
			self._find_expiry(order) or self._find_mismatch(order) or self._find_shortfall(order)
		)
		if reason:
			self._record_order(order)
			order.reject(reason)
			self._changed_orders[order.order_id] = order
			return
		if order.take_profit is not None or order.stop_loss is not None:
			self._brackets[order.order_id] = Bracket(order)
		self._open(order)

	def cancel_order(self, order: Order) -> None:
		"""Cancel what is left of an order. Does nothing if it's already closed.

		Like a new order, this can't use what you just learned to change the same moment. If
		the symbol still has no price for this moment, the order stays open until the moment is
		over, and a price that is yet to come can fill it.

		Args:
			order: An order that was placed here.

		Raises:
			ValueError: If the order was never placed.
		"""
		if order.status == OrderStatus.PENDING:
			raise ValueError(f"Order {order.order_id} was never placed, so it can't be cancelled.")
		if order.status != OrderStatus.OPEN:
			return
		if order.timestamp == self.now or order.symbol in self._priced_symbols:
			self._cancel(order, CANCELLED_BY_STRATEGY)
		else:
			self._to_cancel[order.order_id] = order
			self._expected = None

	# --- ENGINE-FACING ---

	def process(self, event: Event) -> None:
		"""Take in an event: update the market, fill orders and adjust the account.

		collect_updates() then says what happened to your orders.
		"""
		if event.timestamp != self.now:
			self.finish_cancelling()
			self._priced_symbols.clear()
		self.now = event.timestamp
		self._expected = None
		today = event.timestamp.date()
		if today != self._today:
			self._today = today
			self._close_expired(today)
		self.market.update(event)
		match event:
			case MarketEvent():
				if self._starting_equity is None:
					self._starting_equity = self.portfolio.total_equity
				self._priced_symbols.add(event.symbol)
				self._fill_orders(event)
				# Only now, because fills in a bar can't know its close yet
				if event.symbol in self.market.prices:
					self.portfolio.update_price(event.symbol, self.market.prices[event.symbol])
			case Split():
				self._warn_about_options(event)
				self.portfolio.adjust_for_split(event)
				self._exchange.adjust_for_split(event)
			case Dividend():
				self.portfolio.record_dividend(event)
			case FXRate() if event.quote == self.portfolio.base_currency:
				self.portfolio.update_fx_rate(event.base, event.rate)
			case FXRate() if event.base == self.portfolio.base_currency:
				self.portfolio.update_fx_rate(event.quote, 1 / event.rate)
			case _:
				pass  # custom events only reach the strategy

	def finish_cancelling(self) -> None:
		"""Cancel what the strategy gave up during this moment, unless it has filled since."""
		for order in self._to_cancel.values():
			if order.status == OrderStatus.OPEN:
				self._cancel(order, CANCELLED_BY_STRATEGY)
		self._to_cancel = {}

	def settle(self) -> None:
		"""Finish a moment, once all prices with the same timestamp are in.

		Charges for what you borrowed, records your equity, and closes positions if it has
		become too low for them. Earlier, half of a hedge could still have its old price.
		"""
		if self.now is None:
			return
		self.portfolio.charge_borrowing(self.now.date())
		if self.fills and self._starting_equity is not None and not self.portfolio.equity_curve:
			# Without the start, what the first fills gained or cost would be lost
			day_before = self.now - timedelta(days=1)
			self.portfolio.record_equity(day_before, self._starting_equity)
		self.portfolio.record_equity(self.now, self.portfolio.total_equity)
		self._call_margin()

	def close_last_day(self) -> None:
		"""Settle contracts that end on the last day of the data, as no later event will."""
		if self.now is None:
			return
		fills_before = len(self.fills)
		self._close_expired(self.now.date() + timedelta(days=1))
		if len(self.fills) > fills_before:
			self.portfolio.record_equity(self.now, self.portfolio.total_equity)

	def collect_updates(self) -> list[Fill | OrderUpdate]:
		"""Return the fills and order updates since the last call, fills first."""
		if self.now is None:
			return []
		updates: list[Fill | OrderUpdate] = [*self._new_fills]
		for order in self._changed_orders.values():
			if order.status in {OrderStatus.CANCELLED, OrderStatus.REJECTED}:
				logger.debug(
					"Order not completed: time=%s order=%s symbol=%s status=%s reason=%s",
					self.now,
					order.order_id,
					order.symbol,
					order.status.value,
					order.status_reason,
				)
			updates.append(
				OrderUpdate(
					timestamp=self.now,
					order_id=order.order_id,
					parent_id=order.parent_id,
					instrument=order.instrument,
					status=order.status,
					filled_quantity=order.filled_quantity,
					remaining_quantity=order.remaining_quantity,
					reason=order.status_reason,
				)
			)
		self._new_fills = []
		self._changed_orders = {}
		return updates

	def _record_order(self, order: Order) -> None:
		order.timestamp = self.now
		self.orders.append(order)

	def _open(self, order: Order) -> None:
		self._record_order(order)
		self._exchange.add_order(order)
		if self._expected is not None:
			self._expect(order, self._expected)

	def _cancel(self, order: Order, reason: str) -> None:
		order.cancel(reason)
		self._changed_orders[order.order_id] = order
		self._expected = None

	def _find_expiry(self, order: Order) -> str | None:
		"""Say that the contract no longer exists, or None if it does."""
		if self.now is None or not order.instrument.is_expired(self.now.date()):
			return None
		return f"{order.symbol} has expired"

	def _find_mismatch(self, order: Order) -> str | None:
		"""Say that the data has another instrument with this symbol, or None if not."""
		known = self.market.instruments.get(order.symbol)
		if known is None or known is order.instrument or known.is_same_as(order.instrument):
			return None
		return (
			f"{order.symbol} isn't the instrument in your data: check its type, currency and size"
		)

	def _find_shortfall(self, order: Order) -> str | None:
		"""Say why a new order can't be paid, or None if it can or if that isn't known yet.

		This is an estimate, so every fill is checked again at its real price. Sell
		orders are only checked then, because a buy placed before them may fill first.
		"""
		price = self._estimate_price(order)
		if order.side == OrderSide.SELL or self.now is None or price is None:
			return None
		return self.portfolio.find_shortfall(
			order,
			order.quantity,
			price,
			self.estimate_commission(order, price),
			expected=self._expected_change(),
		)

	def _estimate_price(self, order: Order) -> float | None:
		"""The price an order will roughly fill at, or None if there is nothing to go by."""
		if order.limit_price is not None:
			return order.limit_price
		if order.stop_price is not None:
			return order.stop_price
		return self.market.prices.get(order.symbol)

	def _expected_change(self) -> ExpectedChange:
		"""What the open orders will do to your cash and your free margin.

		Kept until the next event, and new orders are added to it. Going through all open
		orders for each new one would be slow when you place hundreds at once.
		"""
		if self._expected is None:
			self._expected = ExpectedChange()
			for order in self.open_orders():
				self._expect(order, self._expected)
		return self._expected

	def _expect(self, order: Order, expected: ExpectedChange) -> None:
		"""Add what an open order will do.

		Only market orders that close something held free anything up, because others may
		never fill. They usually fill before an order placed now. If not, the check at the
		fill still stops an order that can't be paid. Bracket exits don't count: they close.
		Neither do sells that may open a short, as they may close a buy that is still open.
		"""
		price = self._estimate_price(order)
		if price is None or order.parent_id is not None:
			return
		portfolio = self.portfolio
		instrument = order.instrument
		currency = instrument.currency
		quantity = order.remaining_quantity

		taken = expected.closing[order.symbol, order.side]
		closing = portfolio.closing_quantity(order.side, order.symbol, quantity + taken) - taken
		if order.order_type == OrderType.MARKET:
			expected.closing[order.symbol, order.side] += closing
			margin = instrument.margin_to_open(closing, price, portfolio.leverage)
			expected.margin[currency] += margin
			if order.side == OrderSide.SELL and instrument.is_paid_upfront:
				expected.cash[currency] += instrument.value(closing, price)

		if order.side == OrderSide.BUY:
			commission = self.estimate_commission(order, price)
			expected.cash[currency] -= commission
			if instrument.is_paid_upfront:
				expected.cash[currency] -= instrument.value(quantity, price)
			margin = instrument.margin_to_open(quantity - closing, price, portfolio.leverage)
			expected.margin[currency] -= margin + commission / portfolio.leverage

	def _close_expired(self, today: date) -> None:
		"""Settle contracts whose last day is before today, at the latest known prices.

		You can no longer trade them, so there is no commission, spread or volume limit.
		"""
		if self.now is None:
			return
		for order in self.open_orders():
			if order.instrument.is_expired(today):
				self._cancel(order, "the contract expired")
		for position in [*self.portfolio.positions.values()]:
			if not position.instrument.is_expired(today):
				continue
			price = position.instrument.settlement_price(self.market.prices)
			if price is None:
				price = position.last_price
				logger.warning(
					"Expired at its own last price. Add prices of the underlying to settle it "
					"correctly: time=%s symbol=%s price=%g",
					self.now,
					position.instrument.symbol,
					price,
				)
			order = _build_closing_order(position, "expired")
			self._record_order(order)
			fill = Fill(
				order_id=order.order_id,
				instrument=order.instrument,
				side=order.side,
				quantity=order.quantity,
				price=price,
				timestamp=self.now,
			)
			self._book_fill(order, fill)
			self._changed_orders[order.order_id] = order

	def _call_margin(self) -> None:
		"""Close the positions that the equity no longer covers, with market orders."""
		already_closing = {
			order.symbol for order in self._closing_orders if order.status == OrderStatus.OPEN
		}
		for position in self.portfolio.positions_to_close(already_closing):
			symbol = position.instrument.symbol
			logger.warning(
				"Margin call, closing a position: time=%s symbol=%s quantity=%g equity=%.2f",
				self.now,
				symbol,
				position.quantity,
				self.portfolio.total_equity,
			)
			for order in self.open_orders(symbol):  # they could open it again
				self._cancel(order, "margin call")
			closing_order = _build_closing_order(position, "margin call")
			self._open(closing_order)
			self._closing_orders.append(closing_order)

	def _warn_about_options(self, split: Split) -> None:
		"""Say that options on a split stock keep their old strike, so they'd settle wrongly."""
		for position in self.portfolio.positions.values():
			option = position.instrument
			if isinstance(option, Option) and option.underlying == split.symbol:
				logger.warning(
					"A split doesn't adjust the strike of your option, so its value at expiry "
					"will be wrong. Use prices that already include splits: time=%s symbol=%s",
					self.now,
					option.symbol,
				)

	def _fill_orders(self, event: MarketEvent) -> None:
		queue = deque(self._exchange.fillable_orders(event))
		while queue:
			order, rest_of_event = queue.popleft()
			if order.status == OrderStatus.OPEN:
				queue += self._fill_order(order, rest_of_event)

	def _fill_order(self, order: Order, event: MarketEvent) -> list[tuple[Order, MarketEvent]]:
		"""Have the exchange fill one order, and record its fills.

		Returns any bracket exits that can still fill now, each with the part of the
		event that comes after the entry.
		"""
		if reason := self._find_mismatch(order):
			_refuse(order, reason)
			self._changed_orders[order.order_id] = order
			return []
		changed: list[Order] = []
		same_bar_exits: list[tuple[Order, MarketEvent]] = []
		for fill in self._exchange.fill_order(order, event):
			changed.append(order)
			if not self._record_fill(order, fill):
				break
			bracket = self._brackets.get(order.parent_id or order.order_id)
			if bracket is None:
				continue
			if order.parent_id is not None:
				changed += bracket.on_exit_fill(order, fill)
			elif new_exits := bracket.on_entry_fill():
				for leg in new_exits:
					self._open(leg)
				same_bar_exits += bracket.same_bar_exits(event, fill)

		if order.status != OrderStatus.OPEN:
			changed.append(order)
		self._changed_orders |= {o.order_id: o for o in changed}
		return same_bar_exits

	def _record_fill(self, order: Order, fill: Fill) -> bool:
		"""Record a fill with its commission. Returns False if the account can't pay it."""
		commission = self._commission(order, fill)
		reason = self.portfolio.find_shortfall(order, fill.quantity, fill.price, commission)
		if reason is not None:
			_refuse(order, reason)
			return False

		self._book_fill(order, fill.model_copy(update={"commission": commission}))
		return True

	def _book_fill(self, order: Order, fill: Fill) -> None:
		self.fills.append(fill)
		self._new_fills.append(fill)
		self.portfolio.record_fill(fill)
		order.record_fill(fill.quantity)

	def _commission(self, order: Order, fill: Fill) -> float:
		"""Commission due for this fill, given what the order has already paid for.

		Charging the difference keeps a flat per-order fee from being charged again
		on every partial fill.
		"""

		def fee(quantity: float) -> float:
			part = order.model_copy(update={"quantity": quantity})
			return self.estimate_commission(part, fill.price)

		done = order.filled_quantity
		return fee(done + fill.quantity) - (fee(done) if done else 0.0)


def _refuse(order: Order, reason: str) -> None:
	"""Stop an order that can't fill. It only counts as rejected if nothing of it filled."""
	if order.filled_quantity:
		order.cancel(reason)
	else:
		order.reject(reason)


def _build_closing_order(position: Position, reason: str) -> Order:
	"""A market order for the whole position, with why the broker places it."""
	return Order(
		instrument=position.instrument,
		side=OrderSide.SELL if position.quantity > 0 else OrderSide.BUY,
		quantity=abs(position.quantity),
		status_reason=reason,
	)
