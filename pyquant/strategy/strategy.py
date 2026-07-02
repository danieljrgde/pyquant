from abc import ABC, abstractmethod

from pandas import Timestamp

from pyquant.broker.broker import Broker
from pyquant.core.order import Order
from pyquant.event.event import Event, MarketEvent, Session
from pyquant.portfolio.portfolio import Portfolio


class Strategy(ABC):
	"""Plugin boundary for alpha logic. Implement on_timestamp to generate orders."""

	tradeable_sessions: frozenset[Session] = frozenset({Session.REGULAR})

	def on_start(self) -> None: ...  # noqa: B027
	def on_end(self) -> None: ...  # noqa: B027
	def on_event(self, _event: Event) -> None: ...  # noqa: B027

	@abstractmethod
	def on_timestamp(
		self,
		ts: Timestamp,
		prices: dict[str, MarketEvent],
		portfolio: Portfolio,
		broker: Broker,
		sessions: dict[str, Session],
	) -> list[Order]:
		"""Return orders to place; called once per timestamp for tradeable symbols."""
		...
