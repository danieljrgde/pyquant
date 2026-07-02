from pandas import Timestamp

from pyquant.core.currency import Currency
from pyquant.core.instrument import Spot
from pyquant.core.order import Order, OrderSide
from pyquant.core.trade import Trade
from pyquant.event.event import DividendEvent, SplitEvent
from pyquant.portfolio.position import Direction, Position


class Portfolio:
	"""Tracks per-currency cash balances, positions, and equity for a backtest run."""

	def __init__(
		self,
		balances: dict[Currency, float],
		base_currency: Currency | None = None,
		leverage: float = 1.0,
	) -> None:
		# Config
		self._balances: dict[Currency, float] = dict(balances)
		self.base_currency: Currency = base_currency or next(iter(balances))
		self.leverage = leverage

		# State
		self.realized_pnl = 0.0
		self.positions: dict[str, Position] = {}
		self.last_prices: dict[str, float] = {}
		self.fx_rates: dict[Currency, float] = {}

		# Records
		self.closed_pnls: list[tuple[str, float]] = []
		self.trades: list[Trade] = []
		self.equity_curve: list[tuple[Timestamp, float]] = []

	# --- ENGINE-FACING -------------- #

	def update_price(self, symbol: str, price: float) -> None:
		self.last_prices[symbol] = price

	def update_fx_rate(self, currency: Currency, rate: float) -> None:
		self.fx_rates[currency] = rate

	def record_equity(self, ts: Timestamp) -> None:
		self.equity_curve.append((ts, self.total_equity))

	def can_afford(self, order: Order, price: float, commission: float) -> bool:
		if order.side == OrderSide.SELL:
			if isinstance(order.instrument, Spot):
				pos = self.positions.get(order.instrument.symbol)
				available = pos.quantity if pos and pos.quantity > 0 else 0.0
				return available >= order.quantity
			return True
		inst_currency = order.instrument.currency
		available = self._balances.get(inst_currency, 0.0) * self.leverage
		cost = order.quantity * price * order.instrument.get_multiplier() + commission
		return available >= cost

	def book_trade(self, trade: Trade) -> None:
		self.trades.append(trade)
		inst = trade.instrument
		sym = inst.symbol
		mult = inst.get_multiplier()
		currency = inst.currency
		sign = 1 if trade.side == OrderSide.BUY else -1
		signed = sign * trade.quantity

		# Update cash balance
		self._balances[currency] = (
			self._balances.get(currency, 0.0)
			- signed * trade.price * mult
			- trade.commission
		)

		pos = self.positions.get(sym)

		# New position
		if pos is None:
			self.positions[sym] = Position(
				instrument=inst,
				quantity=signed,
				avg_entry_price=trade.price,
				opened_at=trade.timestamp,
				entry_commission=trade.commission,
			)
			return

		# Add to existing position
		if (pos.quantity > 0) == (signed > 0):
			new_qty = pos.quantity + signed
			pos.avg_entry_price = (
				pos.avg_entry_price * abs(pos.quantity) + trade.price * abs(signed)
			) / abs(new_qty)
			pos.quantity = new_qty
			pos.entry_commission += trade.commission
			return

		# Close or reverse position
		closed_qty = min(abs(pos.quantity), abs(signed))
		self._realize(pos, trade.price, closed_qty, trade.commission, currency)
		remaining = pos.quantity + signed
		if remaining == 0:
			del self.positions[sym]
		elif (remaining > 0) == (pos.quantity > 0):
			pos.quantity = remaining
		else:
			self.positions[sym] = Position(
				instrument=inst,
				quantity=remaining,
				avg_entry_price=trade.price,
				opened_at=trade.timestamp,
			)

	def handle_split(self, split: SplitEvent) -> None:
		pos = self.positions.get(split.symbol)
		if pos:
			pos.quantity *= split.ratio
			pos.avg_entry_price /= split.ratio

	def handle_dividend(self, dividend: DividendEvent) -> None:
		pos = self.positions.get(dividend.symbol)
		if pos:  # long is paid, short pays (signed quantity)
			currency = pos.instrument.currency
			self._balances[currency] = (
				self._balances.get(currency, 0.0)
				+ dividend.amount_per_share * pos.quantity
			)

	# --- INTERNAL ------------------- #

	def _realize(
		self,
		pos: Position,
		exit_price: float,
		qty: float,
		exit_commission: float,
		currency: Currency,
	) -> None:
		# Compute raw P&L
		sign = 1 if pos.side == Direction.LONG else -1
		mult = pos.instrument.get_multiplier()
		pnl_raw = sign * (exit_price - pos.avg_entry_price) * qty * mult

		# Pro-rate entry commission for partial closes
		entry_commission = pos.entry_commission * qty / abs(pos.quantity)
		pos.entry_commission -= entry_commission
		pnl_foreign = pnl_raw - exit_commission - entry_commission

		# Convert to base currency and record
		fx = 1.0 if currency == self.base_currency else self.fx_rates.get(currency, 1.0)
		pnl = pnl_foreign * fx
		self.closed_pnls.append((pos.instrument.symbol, pnl))
		self.realized_pnl += pnl

	@property
	def cash(self) -> float:
		return self._balances.get(self.base_currency, 0.0)

	@property
	def buying_power(self) -> float:
		return self.cash * self.leverage

	@property
	def total_equity(self) -> float:
		equity = sum(
			bal * (1.0 if cur == self.base_currency else self.fx_rates.get(cur, 1.0))
			for cur, bal in self._balances.items()
		)
		for sym, p in self.positions.items():
			price = self.last_prices.get(sym, p.avg_entry_price)
			mv = p.market_value(price)
			cur = p.instrument.currency
			fx = 1.0 if cur == self.base_currency else self.fx_rates.get(cur, 1.0)
			equity += mv * fx
		return equity
