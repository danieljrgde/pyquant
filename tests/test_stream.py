import pytest
from pandas import Timestamp

from pyquant.events import Dividend, Event, Timer
from pyquant.stream import EventStream

T1, T2, T3 = (Timestamp(f"2024-01-0{day}") for day in (2, 3, 4))


@pytest.fixture
def stream() -> EventStream:
	return EventStream()


def test_events_come_back_in_time_order(stream, make_bar) -> None:
	late, early, middle = make_bar(T3), make_bar(T1), Timer(timestamp=T2)

	stream.add([late, early])
	stream.add(middle)

	assert list(stream) == [early, middle, late]


def test_events_of_the_same_time_come_back_in_the_order_they_apply(stream, make_bar) -> None:
	timer = Timer(timestamp=T1)
	bar = make_bar(T1)
	dividend = Dividend(timestamp=T1, symbol="AAPL", amount_per_share=1.0)

	stream.add([timer, bar, dividend])

	assert list(stream) == [dividend, bar, timer]


def test_events_from_a_generator_can_be_read_again(stream) -> None:
	stream.add(Timer(timestamp=time) for time in (T1, T2))

	assert [event.timestamp for event in stream] == [T1, T2]
	assert [event.timestamp for event in stream] == [T1, T2]


def test_adding_while_reading_does_not_change_the_running_loop(stream) -> None:
	stream.add([Timer(timestamp=T1), Timer(timestamp=T3)])
	running = iter(stream)

	stream.add(Timer(timestamp=T2))

	assert [event.timestamp for event in running] == [T1, T3]
	assert [event.timestamp for event in stream] == [T1, T2, T3]


def test_same_bars_cannot_be_added_twice(stream, make_bar) -> None:
	stream.add(make_bar(T1))

	with pytest.raises(ValueError, match="two bars for AAPL at 2024-01-02"):
		stream.add([make_bar(T2), make_bar(T1)])

	assert list(stream) == [make_bar(T1)]  # not half of them
	stream.add(make_bar(T2))  # still possible


def test_same_bar_twice_in_one_list_is_refused(stream, make_bar) -> None:
	with pytest.raises(ValueError, match="two bars"):
		stream.add([make_bar(T1), make_bar(T1)])


def test_times_with_and_without_a_time_zone_cannot_be_mixed(stream) -> None:
	stream.add(Timer(timestamp=T1))

	with pytest.raises(ValueError, match="time zone"):
		stream.add(Timer(timestamp=T2.tz_localize("America/New_York")))


def test_time_zones_are_compared_by_moment(stream) -> None:
	tokyo = Event(timestamp=Timestamp("2024-01-02 09:00", tz="Asia/Tokyo"))
	new_york = Event(timestamp=Timestamp("2024-01-02 01:00", tz="America/New_York"))

	stream.add([new_york, tokyo])

	assert list(stream) == [tokyo, new_york]


def test_table_is_refused_with_a_hint(stream) -> None:
	with pytest.raises(TypeError, match="each of its rows"):
		stream.add({"close": [1.0]})
