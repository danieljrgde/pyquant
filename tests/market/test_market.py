import pytest
from pandas import Timestamp

from pyquant.events import Split
from pyquant.market.market import Market
from pyquant.market.order_book import BookLevel, BookSnapshot, BookUpdate
from pyquant.market.prices import Quote, Trade

T1 = Timestamp("2024-01-02")


@pytest.fixture
def market() -> Market:
	return Market()


def test_price_follows_the_latest_event_that_has_one(aapl, market, make_bar, make_book) -> None:
	prices = []
	for event in (
		make_bar(T1, close=102.0),
		Trade(instrument=aapl, timestamp=T1, price=103.0, size=1.0),
		Quote(instrument=aapl, timestamp=T1, bid=100.0, bid_size=1.0, ask=101.0, ask_size=1.0),
		make_book(T1, size=1.0),
		BookUpdate(instrument=aapl, timestamp=T1, asks=[BookLevel(99.5, 1.0)]),
	):
		market.update(event)
		prices.append(market.prices["AAPL"])

	assert prices == pytest.approx([102.0, 103.0, 100.5, 99.5, 99.25])


def test_one_sided_market_keeps_the_last_price(aapl, market) -> None:
	market.update(Trade(instrument=aapl, timestamp=T1, price=103.0, size=1.0))

	market.update(
		Quote(instrument=aapl, timestamp=T1, bid=0.0, bid_size=0.0, ask=101.0, ask_size=1.0)
	)
	market.update(
		BookSnapshot(instrument=aapl, timestamp=T1, bids=[], asks=[BookLevel(101.0, 1.0)])
	)

	assert market.prices == {"AAPL": 103.0}


def test_book_update_without_a_snapshot_is_refused(aapl, market) -> None:
	with pytest.raises(ValueError, match="BookSnapshot first"):
		market.update(BookUpdate(instrument=aapl, timestamp=T1, asks=[BookLevel(99.5, 1.0)]))


def test_split_rescales_the_price_and_drops_the_book(market, make_book) -> None:
	market.update(make_book(T1, size=1.0))

	market.update(Split(timestamp=T1, symbol="AAPL", ratio=2.0))

	assert market.prices == {"AAPL": 49.75}
	assert not market.books
