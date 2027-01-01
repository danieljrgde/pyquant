from collections.abc import Iterable, Iterator

import pandas as pd

from pyquant.events import Event, Timer
from pyquant.market.prices import Bar, MarketEvent


class EventStream:
	"""Everything that happens in a backtest, in time order.

	Add events in any order. Going through the stream gives them back oldest first, exactly as
	a backtest sees them, and you can do that as often as you like. At the same moment, splits,
	dividends and your own events come first, then prices, then timers.

	Example:
		Prices, and a kind of event of your own:

		>>> from pyquant import Bar, Event, EventStream, Stock
		>>> from sample_data import make_prices  # made-up prices, from the examples folder
		>>> class News(Event):
		...     headline: str
		>>> aapl = Stock(symbol="AAPL")
		>>> stream = EventStream()
		>>> for row in make_prices(days=3).itertuples():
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
		>>> stream.add(News(timestamp="2022-01-04 14:00", headline="Record sales"))
		>>> for event in stream:
		...     print(event.timestamp, type(event).__name__)
		2022-01-03 00:00:00 Bar
		2022-01-04 00:00:00 Bar
		2022-01-04 14:00:00 News
		2022-01-05 00:00:00 Bar
	"""

	def __init__(self) -> None:
		self._events: list[Event] = []
		self._bar_keys: set[tuple[str, pd.Timestamp]] = set()

	def add(self, events: Event | Iterable[Event]) -> None:
		"""Add one event, or several at once.

		If something is wrong with one of them, none are added.

		Args:
			events: An event, or any collection of events, such as a list of bars or another
				stream. They can be in any order.

		Raises:
			TypeError: If something isn't an event.
			ValueError: If a symbol already has a bar at that time, or if only some of the
				times have a time zone.

		Example:
			>>> from pyquant import EventStream, Timer
			>>> stream = EventStream()
			>>> stream.add(Timer(timestamp="2024-01-31"))
			>>> stream.add([Timer(timestamp="2024-03-28"), Timer(timestamp="2024-02-29")])
			>>> [str(event.timestamp.date()) for event in stream]
			['2024-01-31', '2024-02-29', '2024-03-28']
		"""
		# An event is itself iterable, over its fields, so this check has to come first
		new_events = [events] if isinstance(events, Event) else list(events)
		for event in new_events:
			if not isinstance(event, Event):
				raise TypeError(
					f"A stream holds only events, but got {event!r} ({type(event).__name__}). "
					"If you have a table, create an event for each of its rows, such as a Bar."
				)
		# The events already here agree with each other, so one of them is enough
		times = [event.timestamp for event in [*self._events[:1], *new_events]]
		if len({time.tzinfo is None for time in times}) > 1:
			raise ValueError(
				"Some events have a time zone and others don't, so they can't be put in order. "
				"Use the same for all. To remove it from a table: table.tz_localize(None)."
			)
		new_keys: set[tuple[str, pd.Timestamp]] = set()
		for event in new_events:
			if isinstance(event, Bar):
				key = (event.symbol, event.timestamp)
				if key in self._bar_keys or key in new_keys:
					raise ValueError(
						f"There are two bars for {event.symbol} at {event.timestamp}. If you "
						"added the same bars twice, start again with a new EventStream."
					)
				new_keys.add(key)
		self._bar_keys |= new_keys
		self._events += new_events

	def __iter__(self) -> Iterator[Event]:
		# A new list each time, so adding events while going through it can't disturb the loop
		return iter(sorted(self._events, key=lambda event: (event.timestamp, replay_rank(event))))


def replay_rank(event: Event) -> int:
	"""Return the place of an event among those with the same timestamp, lowest first.

	Splits, dividends, rates and sessions apply to the prices next to them, so they go
	first. Timers go last, when all prices are in.
	"""
	match event:
		case MarketEvent():
			return 1
		case Timer():
			return 2
		case _:
			return 0
