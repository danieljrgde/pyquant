from abc import ABC, abstractmethod

from pyquant.orders import Order, OrderSide


class Commission(ABC):
	"""What a broker charges for a trade. Subclass it to add the fees of your broker.

	Example:
		Half a cent per share, but at least one dollar:

		>>> from pyquant import Broker, Commission
		>>> class PerShare(Commission):
		...     def calculate(self, order, execution_price):
		...         return max(order.quantity * 0.005, 1.0)
		>>> broker = Broker(cash=10_000, commission=PerShare())
	"""

	@abstractmethod
	def calculate(self, order: Order, execution_price: float) -> float:
		"""Return the fee for the whole `order.quantity`.

		If an order fills in parts, each part is charged what the fee grew since the last
		one, so a flat fee is only charged once.

		Args:
			order: The order to charge for.
			execution_price: The price it fills at, with spread and slippage.

		Returns:
			The fee, in the currency of the instrument.
		"""


class FixedCommission(Commission):
	"""A flat fee per order, whatever its size.

	Args:
		buy_fixed: The fee for a buy order.
		sell_fixed: The fee for a sell order. The same as for a buy, unless you say so.

	Example:
		>>> from pyquant import Broker, FixedCommission, PercentageCommission
		>>> broker = Broker(cash=10_000, commission=FixedCommission(1.0))

		A flat fee and a percentage together:

		>>> both = [FixedCommission(1.0), PercentageCommission(0.0005)]
		>>> broker = Broker(cash=10_000, commission=both)
	"""

	def __init__(self, buy_fixed: float = 1.0, sell_fixed: float | None = None) -> None:
		self.buy_fixed = buy_fixed  #: the fee for a buy order
		#: The fee for a sell order
		self.sell_fixed = buy_fixed if sell_fixed is None else sell_fixed

	def calculate(self, order: Order, execution_price: float) -> float:
		return self.buy_fixed if order.side == OrderSide.BUY else self.sell_fixed


class PercentageCommission(Commission):
	r"""A fraction of the traded value.

	.. math::

		\text{commission} = \text{quantity} \times \text{price} \times \text{rate}

	For contracts, the value also counts the contract size.

	Args:
		buy_pct: The rate for a buy order: 0.001 is 0.1%.
		sell_pct: The rate for a sell order. The same as for a buy, unless you say so.

	Example:
		>>> from pyquant import Order, OrderSide, PercentageCommission, Stock
		>>> order = Order(instrument=Stock(symbol="AAPL"), side=OrderSide.BUY, quantity=10)
		>>> PercentageCommission(0.002).calculate(order, execution_price=150)
		3.0
	"""

	def __init__(self, buy_pct: float = 0.001, sell_pct: float | None = None) -> None:
		self.buy_pct = buy_pct  #: the rate for a buy order
		#: The rate for a sell order
		self.sell_pct = buy_pct if sell_pct is None else sell_pct

	def calculate(self, order: Order, execution_price: float) -> float:
		pct = self.buy_pct if order.side == OrderSide.BUY else self.sell_pct
		return order.instrument.value(order.quantity, execution_price) * pct
