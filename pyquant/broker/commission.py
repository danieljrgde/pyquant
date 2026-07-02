from abc import ABC, abstractmethod

from pyquant.core.order import Order, OrderSide

# -------------------------------- #
# --- BASE CLASS ----------------- #
# -------------------------------- #


class Commission(ABC):
	"""Plugin boundary for brokerage commission calculation.

	Subclass this to model your broker's fee structure. The framework calls
	calculate() once per filled order; the result is deducted from portfolio
	cash and recorded on the resulting Trade.

	The execution_price passed in is the actual fill price after slippage, so
	percentage-based implementations will compute the correct notional value
	without any further adjustment.
	"""

	@abstractmethod
	def calculate(self, order: Order, execution_price: float) -> float: ...


# -------------------------------- #
# --- BUILT-IN IMPLEMENTATIONS --- #
# -------------------------------- #


class FixedCommission(Commission):
	"""A flat fee per order, with separate buy and sell rates."""

	def __init__(self, buy_fixed: float = 1.0, sell_fixed: float = 1.0):
		self.buy_fixed = buy_fixed
		self.sell_fixed = sell_fixed

	def calculate(self, order: Order, execution_price: float) -> float:
		return self.buy_fixed if order.side == OrderSide.BUY else self.sell_fixed


class PercentageCommission(Commission):
	"""A percentage of notional value, with separate buy and sell rates."""

	def __init__(self, buy_pct: float = 0.001, sell_pct: float = 0.001):
		self.buy_pct = buy_pct
		self.sell_pct = sell_pct

	def calculate(self, order: Order, execution_price: float) -> float:
		pct = self.buy_pct if order.side == OrderSide.BUY else self.sell_pct
		notional = execution_price * order.quantity * order.instrument.get_multiplier()
		return notional * pct
