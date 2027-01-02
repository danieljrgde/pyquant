"""What you own: cash, positions, and the profit or loss made with them."""

import math
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from pydantic import ConfigDict

from pyquant.events import Dividend, Split
from pyquant.market.instrument import Currency, Instrument, Option, Spot
from pyquant.model import Model, Timestamp
from pyquant.orders import Fill, Order, OrderSide

DAYS_PER_YEAR = 365


class ClosedTrade(Model):
	"""A position from the moment you opened it until you held nothing of it anymore.

	It's one trade, no matter in how many parts you bought and sold. Prices are averages of
	all parts, in shares as they were at the end if there was a split.

	You don't create it yourself. Find them in `results.closed_trades`, or as a table in
	`results.trades_table`.

	Example:
		>>> from pyquant import Backtest, Bar, Broker, EventStream, Stock
		>>> from sample_data import make_prices  # both are in the examples folder
		>>> from sma_crossover import SmaCrossover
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
		>>> results = Backtest(SmaCrossover(), Broker(cash=10_000)).run(stream)
		>>> trade = results.closed_trades[0]
		>>> print(f"{trade.entry_price:.2f} to {trade.exit_price:.2f}: {trade.pnl:,.0f}")
		103.31 to 157.62: 5,081
	"""

	model_config = ConfigDict(frozen=True)

	instrument: Instrument  #: what you traded
	quantity: float  #: all you ever bought into it, or sold short if negative
	entry_price: float  #: average price of getting in
	exit_price: float  #: average price of getting out
	opened_at: Timestamp  #: time of the first fill
	closed_at: Timestamp  #: time of the last fill
	commission: float  #: what the broker charged for all parts, in the base currency
	pnl: float  #: profit in the base currency, after commission, without dividends or borrowing


@dataclass(slots=True, kw_only=True)
class ExpectedChange:
	"""What open orders will add to your account, or take from it if negative."""

	cash: defaultdict[Currency, float] = field(default_factory=lambda: defaultdict(float))
	margin: defaultdict[Currency, float] = field(  # margin that is free
		default_factory=lambda: defaultdict(float)
	)
	closing: defaultdict[tuple[str, OrderSide], float] = field(  # how much of what you hold
		default_factory=lambda: defaultdict(float)
	)


class Position(Model):
	"""What you hold of one instrument.

	You don't create it yourself. Find them in `portfolio.positions`, by symbol. Read from
	it, but don't change it.

	Example:
		>>> from pyquant import Bar, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         position = self.portfolio.positions.get("AAPL")
		...         if position and position.unrealized_pnl < -500:
		...             self.sell(position.instrument, position.quantity)
	"""

	instrument: Instrument  #: what you hold
	quantity: float  #: positive if you own it (long), negative if you sold it short
	avg_entry_price: float  #: average price of what is still open
	last_price: float  #: what it was last valued at
	opened_at: Timestamp  #: time of the first fill
	entry_commission: float = 0.0  #: commission for what is still open
	realized_pnl: float = 0.0  #: profit of the parts already closed, in the base currency
	_total_quantity: float = 0.0  # signed, with the parts already closed
	_entry_value: float = 0.0  # quantity * price of all entries
	_exit_value: float = 0.0  # the same for all exits
	_commission: float = 0.0  # of the parts already closed, in the base currency

	def model_post_init(self, context: object, /) -> None:
		self._total_quantity = self.quantity
		self._entry_value = self.quantity * self.avg_entry_price

	@property
	def market_value(self) -> float:
		"""What it adds to your equity. Negative for a short, which you still have to buy back.

		For a future it's the profit or loss so far, because you never paid its full value.
		"""
		if not self.instrument.is_paid_upfront:
			return self.unrealized_pnl
		return self.instrument.value(self.quantity, self.last_price)

	@property
	def unrealized_pnl(self) -> float:
		r"""Profit or loss if you closed it at the last price, before commission.

		.. math::

			\text{quantity} \times (\text{last price} - \text{average entry price})
			\times \text{multiplier}

		"""
		return self.instrument.value(self.quantity, self.last_price - self.avg_entry_price)

	# --- ENGINE-FACING ---

	def add(self, quantity: float, price: float, commission: float) -> None:
		"""Make the position larger. The quantity is signed, like the position's."""
		total = self.quantity + quantity
		self.avg_entry_price = (self.avg_entry_price * self.quantity + price * quantity) / total
		self.quantity = total
		self.last_price = price
		self.entry_commission += commission
		self._total_quantity += quantity
		self._entry_value += quantity * price

	def record_exit(self, quantity: float, price: float, *, pnl: float, commission: float) -> None:
		"""Count what a closed part earned and cost. The quantity is signed as before."""
		self._exit_value += quantity * price
		self.realized_pnl += pnl
		self._commission += commission

	def to_closed_trade(self, closed_at: Timestamp) -> ClosedTrade:
		"""Sum up the whole trade, once everything is closed."""
		return ClosedTrade(
			instrument=self.instrument,
			quantity=self._total_quantity,
			entry_price=self._entry_value / self._total_quantity,
			exit_price=self._exit_value / self._total_quantity,
			opened_at=self.opened_at,
			closed_at=closed_at,
			commission=self._commission,
			pnl=self.realized_pnl,
		)

	def adjust_for_split(self, ratio: float) -> None:
		"""Rescale to post-split shares: more shares, each at a lower price."""
		self.quantity *= ratio
		self.avg_entry_price /= ratio
		self.last_price /= ratio
		self._total_quantity *= ratio


class Portfolio:
	"""What you own: cash in one or more currencies, and positions.

	The broker keeps it up to date. In a strategy, you get it as `self.portfolio`. Read from
	it, but don't change it.

	Args:
		cash: An amount in the base currency, or an amount for each currency.
		base_currency: What totals are in. By default the first in `cash`, or US dollars.
		leverage: How many times your equity you can invest.
		short_selling: Whether you can sell what you don't hold.
		interest_rate: Yearly cost of borrowed money.
		borrow_fee: Yearly cost of borrowed shares.

	Raises:
		ValueError: If `leverage` isn't positive, or a rate is negative.

	Example:
		Buy for a tenth of what you have:

		>>> from pyquant import Bar, Strategy
		>>> class MyStrategy(Strategy):
		...     def on_bar(self, bar: Bar) -> None:
		...         value = self.portfolio.total_equity * 0.10
		...         self.buy(bar.instrument, value // bar.close)
	"""

	def __init__(
		self,
		cash: float | Mapping[Currency, float],
		*,
		base_currency: Currency | None = None,
		leverage: float = 1.0,
		short_selling: bool = False,
		interest_rate: float = 0.0,
		borrow_fee: float = 0.0,
	) -> None:
		if leverage <= 0:
			raise ValueError("leverage must be positive.")
		if interest_rate < 0 or borrow_fee < 0:
			raise ValueError("interest_rate and borrow_fee can't be negative.")
		if not isinstance(cash, Mapping):
			cash = {base_currency or Currency.USD: cash}
		if not cash:
			raise ValueError("Give the cash of at least one currency.")

		# Config
		self.base_currency: Currency = base_currency or next(iter(cash))  #: what totals are in
		self.leverage = leverage  #: how many times your equity you can invest
		self.short_selling = short_selling  #: whether you can sell what you don't hold
		self.interest_rate = interest_rate  #: yearly cost of borrowed money
		self.borrow_fee = borrow_fee  #: yearly cost of borrowed shares

		# State
		self._balances: dict[Currency, float] = dict(cash)
		self.realized_pnl: float = 0.0  #: profit or loss of all you closed so far, after commission
		self.borrowing_costs: float = (
			0.0  #: interest and borrow fees paid so far, in the base currency
		)
		#: what you hold, by symbol; closed ones are removed
		self.positions: dict[str, Position] = {}
		self.fx_rates: dict[Currency, float] = {}  #: value of each currency in the base currency
		self._last_day: date | None = None
		self._costs_per_day: dict[Currency, float] = {}  # for what was borrowed on that day
		# Sums over all positions, kept until something changes. None if not known yet.
		self._total_equity: float | None = None
		self._margin_used: float | None = None

		# Records
		self.closed_trades: list[ClosedTrade] = []  #: every position you closed, oldest first
		self.equity_curve: list[tuple[Timestamp, float]] = []  #: time and equity of every moment

	# --- STRATEGY-FACING ---

	@property
	def cash(self) -> float:
		"""Cash in the base currency. Negative if you borrowed money."""
		return self._balances.get(self.base_currency, 0.0)

	@property
	def buying_power(self) -> float:
		"""The most you can buy for right now, in the base currency.

		It's the smaller of two amounts: your cash plus what you can still borrow, and
		`margin_available` times the leverage. Without leverage and shorts, that is your cash.
		Open orders aren't subtracted here, but the broker counts them when you place another.
		"""
		return self.buying_power_in(self.base_currency)

	@property
	def margin_used(self) -> float:
		"""Equity set aside for your positions, in the base currency."""
		if self._margin_used is None:
			self._margin_used = sum(self._margin_used_by(p) for p in self.positions.values())
		return self._margin_used

	@property
	def margin_available(self) -> float:
		"""Equity left for new positions, `total_equity` - `margin_used`. Can be negative."""
		return self.total_equity - self.margin_used

	@property
	def total_equity(self) -> float:
		r"""What everything is worth together, in the base currency.

		.. math::

			\text{equity} = \text{cash} + \sum_{\text{positions}} \text{market value}

		"""
		if self._total_equity is None:
			self._total_equity = self._in_base_currency(self._balances) + sum(
				position.market_value * self._fx_rate(position.instrument.currency)
				for position in self.positions.values()
			)
		return self._total_equity

	def quantity_held(self, symbol: str) -> float:
		"""Return how much of a symbol you hold.

		Args:
			symbol: The symbol, such as `bar.symbol`.

		Returns:
			The quantity. Negative if you're short, and 0 if you have none.
		"""
		position = self.positions.get(symbol)
		return position.quantity if position else 0.0

	def buying_power_in(self, currency: Currency) -> float:
		"""Return the most you can buy for in a currency.

		Args:
			currency: The currency of what you want to buy.

		Returns:
			The amount, in that currency.
		"""
		free = self.leverage * self.margin_available / self._fx_rate(currency)
		cash = self._spendable_cash(currency, ExpectedChange())
		return free if _exceeds(cash, free, scale=self.total_equity) else cash

	def _spendable_cash(self, currency: Currency, expected: ExpectedChange) -> float:
		"""Cash in `currency` plus what can still be borrowed against total equity.

		Debt in other currencies counts against the same limit.
		"""
		balances = Counter(self._balances)
		balances.update(expected.cash)
		cash = balances[currency]
		borrowed_elsewhere = sum(
			-balance * self._fx_rate(other)
			for other, balance in balances.items()
			if other != currency and balance < 0
		)
		borrowable = (self.leverage - 1.0) * self.total_equity - borrowed_elsewhere
		return cash + borrowable / self._fx_rate(currency)

	# --- ENGINE-FACING ---

	def closing_quantity(self, side: OrderSide, symbol: str, quantity: float) -> float:
		"""How much of a trade closes what you hold. The rest opens a new position."""
		against = max(-side.sign * self.quantity_held(symbol), 0.0)
		return quantity if math.isclose(quantity, against) else min(quantity, against)

	def find_shortfall(
		self,
		order: Order,
		quantity: float,
		price: float,
		commission: float,
		*,
		expected: ExpectedChange | None = None,
	) -> str | None:
		"""Say why the account can't trade part of an order at a price, or None if it can.

		Closing a position is always possible, because it lowers the risk.
		"""
		expected = expected or ExpectedChange()
		instrument = order.instrument
		closing = self.closing_quantity(order.side, order.symbol, quantity)
		opening = quantity - closing
		if opening == 0:
			return None
		if order.side == OrderSide.SELL:
			if isinstance(instrument, Option):
				return f"can't sell options you don't hold: {opening:g} {order.symbol} too many"
			if isinstance(instrument, Spot) and not self.short_selling:
				return (
					f"not enough to sell: needs {quantity:g} {order.symbol}, {closing:g} held "
					"(short_selling is off)"
				)

		currency = instrument.currency
		equity = self.total_equity
		if order.side == OrderSide.BUY and instrument.is_paid_upfront:
			cost = instrument.value(quantity, price) + commission
			left = self._spendable_cash(currency, expected)
			if _exceeds(cost, left, scale=equity):
				return f"insufficient buying power: needs {cost:.2f} {currency}, {left:.2f} left"

		# The commission is part of the cost, so with leverage you can borrow for it too
		needed = instrument.margin_to_open(opening, price, self.leverage)
		needed += commission / self.leverage
		needed *= self._fx_rate(currency)
		free = self.margin_available + self._in_base_currency(expected.margin)
		if closing:
			free += self._margin_used_by(self.positions[order.symbol])  # it closes completely
		if _exceeds(needed, free, scale=equity):
			base = self.base_currency
			return f"insufficient margin: needs {needed:.2f} {base}, {free:.2f} left"
		return None

	def positions_to_close(self, already_closing: set[str]) -> list[Position]:
		"""Positions the broker must close, because the equity is too low to keep them all.

		Those that need the most margin go first, until the equity can cover the rest.
		`already_closing` has the symbols that are on their way out.
		"""
		equity = self.total_equity
		to_keep = sum(
			p.instrument.margin_to_keep(p.quantity, p.last_price, self.leverage)
			* self._fx_rate(p.instrument.currency)
			for p in self.positions.values()
		)
		if equity >= to_keep:
			return []

		margins = {
			symbol: self._margin_used_by(position)
			for symbol, position in self.positions.items()
			if symbol not in already_closing
		}
		needed = sum(margins.values())
		closing = []
		for symbol in sorted(margins, key=margins.__getitem__, reverse=True):
			if equity >= needed:
				break
			needed -= margins[symbol]
			closing.append(self.positions[symbol])
		return closing

	def charge_borrowing(self, today: date) -> None:
		"""Charge for each night since the last call, for what was borrowed at that time."""
		if self._last_day is not None and today > self._last_day:
			nights = (today - self._last_day).days
			for currency, cost in self._costs_per_day.items():
				self._add_cash(currency, -cost * nights)
				self.borrowing_costs += cost * nights * self._fx_rate(currency)
		self._last_day = today
		self._costs_per_day = self._borrowing_costs_per_day()

	def update_price(self, symbol: str, price: float) -> None:
		"""Value a position at a new price. Does nothing if there is no position."""
		if position := self.positions.get(symbol):
			position.last_price = price
			self._forget_totals()

	def update_fx_rate(self, currency: Currency, rate: float) -> None:
		self.fx_rates[currency] = rate
		self._forget_totals()

	def record_equity(self, ts: Timestamp, equity: float) -> None:
		"""Add a point to the equity curve, or correct the last one if it has the same time."""
		if self.equity_curve and self.equity_curve[-1][0] == ts:
			self.equity_curve.pop()
		self.equity_curve.append((ts, equity))

	def record_fill(self, fill: Fill) -> None:
		symbol = fill.instrument.symbol
		change = fill.side.sign * fill.quantity
		paid = fill.commission
		if fill.instrument.is_paid_upfront:
			paid += fill.instrument.value(change, fill.price)
		self._add_cash(fill.instrument.currency, -paid)  # forgets the totals too

		position = self.positions.get(symbol)
		if position is None:
			self._open_position(fill, change, fill.commission)
			return

		# Add to the position
		if (position.quantity > 0) == (change > 0):
			position.add(change, fill.price, fill.commission)
			return

		# Close it, reduce it or reverse it
		self._realize(position, fill)
		remaining = position.quantity + change
		if math.isclose(position.quantity, -change):  # tolerate summed partial fills
			self._close_position(position, fill)
		elif (remaining > 0) == (position.quantity > 0):
			position.quantity = remaining
			position.last_price = fill.price
		else:
			self._close_position(position, fill)
			self._open_position(fill, remaining, 0.0)

	def record_dividend(self, dividend: Dividend) -> None:
		position = self.positions.get(dividend.symbol)
		if position:  # long is paid, short pays (signed quantity)
			amount = dividend.amount_per_share * position.quantity
			self._add_cash(position.instrument.currency, amount)

	def adjust_for_split(self, split: Split) -> None:
		if position := self.positions.get(split.symbol):
			position.adjust_for_split(split.ratio)
			self._forget_totals()

	def _forget_totals(self) -> None:
		"""Call this after every change to the balances, the positions or the rates."""
		self._total_equity = None
		self._margin_used = None

	def _add_cash(self, currency: Currency, amount: float) -> None:
		self._balances[currency] = self._balances.get(currency, 0.0) + amount
		self._forget_totals()

	def _margin_used_by(self, position: Position) -> float:
		instrument = position.instrument
		margin = instrument.margin_to_open(position.quantity, position.last_price, self.leverage)
		return margin * self._fx_rate(instrument.currency)

	def _borrowing_costs_per_day(self) -> dict[Currency, float]:
		"""Interest on borrowed money plus the fee for borrowed shares, in each currency."""
		borrowed_shares: defaultdict[Currency, float] = defaultdict(float)
		for position in self.positions.values():
			if position.quantity < 0 and position.instrument.is_paid_upfront:
				borrowed_shares[position.instrument.currency] -= position.market_value
		costs = {}
		for currency, balance in self._balances.items():
			# The broker keeps the money from a short sale, so it can't lower your loan
			loan = max(borrowed_shares[currency] - balance, 0.0)
			yearly = loan * self.interest_rate + borrowed_shares[currency] * self.borrow_fee
			if yearly:
				costs[currency] = yearly / DAYS_PER_YEAR
		return costs

	def _in_base_currency(self, amounts: Mapping[Currency, float]) -> float:
		# An empty balance needs no rate
		return sum(amount * self._fx_rate(c) for c, amount in amounts.items() if amount)

	def _fx_rate(self, currency: Currency) -> float:
		"""Units of base currency per unit of `currency`."""
		if currency == self.base_currency:
			return 1.0
		if currency not in self.fx_rates:
			raise ValueError(
				f"No FX rate for {currency}/{self.base_currency}. "
				f"Send an FXRate before holding or trading {currency}."
			)
		return self.fx_rates[currency]

	def _open_position(self, fill: Fill, quantity: float, commission: float) -> None:
		self.positions[fill.instrument.symbol] = Position(
			instrument=fill.instrument,
			quantity=quantity,
			avg_entry_price=fill.price,
			last_price=fill.price,
			opened_at=fill.timestamp,
			entry_commission=commission,
		)

	def _close_position(self, position: Position, fill: Fill) -> None:
		del self.positions[position.instrument.symbol]
		self.closed_trades.append(position.to_closed_trade(fill.timestamp))

	def _realize(self, position: Position, fill: Fill) -> None:
		"""Record the profit or loss of the part of a position that a fill closes."""
		held = abs(position.quantity)
		closed = min(held, fill.quantity)
		quantity = math.copysign(closed, position.quantity)
		gain = position.instrument.value(quantity, fill.price - position.avg_entry_price)

		if not position.instrument.is_paid_upfront:
			self._add_cash(position.instrument.currency, gain)

		# The closed part carries its share of the entry commission
		entry_commission = position.entry_commission * closed / held
		position.entry_commission -= entry_commission

		commission = fill.commission + entry_commission
		rate = self._fx_rate(position.instrument.currency)
		pnl = (gain - commission) * rate
		position.record_exit(quantity, fill.price, pnl=pnl, commission=commission * rate)
		self.realized_pnl += pnl


def _exceeds(needed: float, left: float, *, scale: float) -> bool:
	"""Whether it's more than what is left, apart from float error in amounts this large."""
	return needed > left and not math.isclose(needed, left, abs_tol=1e-12 * abs(scale))
