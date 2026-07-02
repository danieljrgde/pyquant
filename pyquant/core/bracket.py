from dataclasses import dataclass

from pyquant.core.order import LimitOrder, Order, StopOrder


@dataclass(kw_only=True)
class BracketOrder:
	"""Entry order with paired take-profit and stop-loss legs linked as OCO."""

	entry: Order
	take_profit: LimitOrder
	stop_loss: StopOrder
