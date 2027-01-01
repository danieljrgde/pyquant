"""What trading costs besides commission, for data without quotes: spread and slippage."""

from abc import ABC, abstractmethod

from pyquant.market.prices import Bar, Trade
from pyquant.orders import Order, OrderSide


class Spread(ABC):
	"""Estimates bid and ask, for data without quotes. Subclass it for your own estimate.

	You buy at the ask and sell at the bid, so you lose the spread by buying and selling
	once. Quotes and order books already show it, so there it isn't used.

	Example:
		A spread that is never below one cent:

		>>> from pyquant import Broker, Spread
		>>> class AtLeastOneCent(Spread):
		...     def get_bid_ask(self, event):
		...         half = max(event.last_price * 0.0005, 0.01) / 2
		...         return event.last_price - half, event.last_price + half
		>>> broker = Broker(cash=10_000, spread=AtLeastOneCent())
	"""

	@abstractmethod
	def get_bid_ask(self, event: Bar | Trade) -> tuple[float, float]:
		"""Estimate bid and ask around the last price of a bar or trade.

		Args:
			event: The bar or trade an order fills on. Its `last_price` is the price without
				any costs.

		Returns:
			The bid and the ask, in that order.
		"""


class FixedSpread(Spread):
	r"""Bid and ask lie a fixed fraction of the price apart.

	.. math::

		\text{bid} = \text{price} \times \left(1 - \frac{\text{spread}}{2}\right)
		\qquad
		\text{ask} = \text{price} \times \left(1 + \frac{\text{spread}}{2}\right)

	Args:
		spread_pct: The distance as a fraction of the price: 0.0005 is 0.05%.

	Example:
		>>> from pyquant import Broker, FixedSpread
		>>> broker = Broker(cash=10_000, spread=FixedSpread(0.001))

		What it does to a price of 100:

		>>> from pyquant import Stock, Trade
		>>> trade = Trade(
		...     instrument=Stock(symbol="A"), timestamp="2024-01-02", price=100, size=1
		... )
		>>> bid, ask = FixedSpread(0.001).get_bid_ask(trade)
		>>> print(f"{bid:.2f} {ask:.2f}")
		99.95 100.05
	"""

	def __init__(self, spread_pct: float = 0.0005) -> None:
		self.spread_pct = spread_pct  #: the distance as a fraction of the price

	def get_bid_ask(self, event: Bar | Trade) -> tuple[float, float]:
		half = event.last_price * self.spread_pct / 2
		return event.last_price - half, event.last_price + half


class Slippage(ABC):
	"""How much worse than bid and ask an order fills, for data without quotes.

	Your order isn't alone, and the price can move before it arrives. Limit orders never
	pay slippage. Subclass it to model how order size or market conditions move the price.

	Example:
		Selling costs more than buying, as in a nervous market:

		>>> from pyquant import Broker, OrderSide, Slippage
		>>> class Nervous(Slippage):
		...     def apply(self, order, bid, ask, event):
		...         return ask * 1.001 if order.side == OrderSide.BUY else bid * 0.997
		>>> broker = Broker(cash=10_000, slippage=Nervous())
	"""

	@abstractmethod
	def apply(self, order: Order, bid: float, ask: float, event: Bar | Trade) -> float:
		"""Return the price the order fills at.

		Args:
			order: The order. Its `quantity` is only the part that fills now.
			bid: What a seller gets before slippage.
			ask: What a buyer pays before slippage.
			event: The bar or trade it fills on.

		Returns:
			The price, above the ask for a buy and below the bid for a sell.
		"""


class FixedSlippage(Slippage):
	r"""Every order fills a fixed fraction worse than the ask or bid.

	.. math::

		\text{you pay} = \text{ask} \times (1 + \text{slippage})
		\qquad
		\text{you get} = \text{bid} \times (1 - \text{slippage})

	Args:
		slippage_pct: The fraction: 0.001 is 0.1%.

	Example:
		>>> from pyquant import Broker, FixedSlippage
		>>> broker = Broker(cash=10_000, slippage=FixedSlippage(0.0005))
	"""

	def __init__(self, slippage_pct: float = 0.001) -> None:
		self.slippage_pct = slippage_pct  #: the fraction

	def apply(self, order: Order, bid: float, ask: float, event: Bar | Trade) -> float:
		if order.side == OrderSide.BUY:
			return ask * (1 + self.slippage_pct)
		return bid * (1 - self.slippage_pct)


class VolumeSlippage(Slippage):
	r"""The larger your share of the volume, the worse the price.

	.. math::

		\text{you pay} = \text{ask} \times
		\left(1 + \text{impact} \times \frac{\text{quantity}}{\text{volume}}\right)

	A sell gets that much less than the bid instead. With an impact of 0.1, an order for 5%
	of the volume fills 0.5% worse.

	Args:
		impact: How strongly your share of the volume moves the price.

	Example:
		>>> from pyquant import Broker, VolumeSlippage
		>>> broker = Broker(cash=10_000, slippage=VolumeSlippage(impact=0.2))
	"""

	def __init__(self, impact: float = 0.1) -> None:
		self.impact = impact  #: how strongly your share of the volume moves the price

	def apply(self, order: Order, bid: float, ask: float, event: Bar | Trade) -> float:
		volume = event.volume if isinstance(event, Bar) else event.size
		vol_pct = order.quantity / volume if volume else 0.0
		if order.side == OrderSide.BUY:
			return ask * (1 + self.impact * vol_pct)
		return bid * (1 - self.impact * vol_pct)
