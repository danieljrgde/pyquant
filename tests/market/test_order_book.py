import pytest
from pandas import Timestamp

from pyquant.market.order_book import BookLevel, BookSnapshot, BookUpdate, OrderBook

T1 = Timestamp("2024-01-02 09:30:00")
T2 = Timestamp("2024-01-02 09:30:01")


@pytest.fixture
def book(aapl) -> OrderBook:
	"""Two levels a side, and given out of order."""
	return OrderBook(
		BookSnapshot(
			instrument=aapl,
			timestamp=T1,
			bids=[BookLevel(98.0, 2.0), BookLevel(99.0, 1.0)],
			asks=[BookLevel(102.0, 4.0), BookLevel(101.0, 3.0)],
		)
	)


def test_levels_are_sorted_best_first(book) -> None:
	assert book.bids == [(99.0, 1.0), (98.0, 2.0)]
	assert book.asks == [(101.0, 3.0), (102.0, 4.0)]
	assert (book.best_bid, book.best_ask) == ((99.0, 1.0), (101.0, 3.0))
	assert book.mid_price == pytest.approx(100.0)


def test_update_adds_changes_and_removes_levels(book, aapl) -> None:
	book.update(
		BookUpdate(
			instrument=aapl,
			timestamp=T2,
			bids=[BookLevel(99.0, 0.0), BookLevel(98.5, 7.0)],
			asks=[BookLevel(101.0, 9.0), BookLevel(150.0, 0.0)],
		)
	)

	assert book.bids == [(98.5, 7.0), (98.0, 2.0)]
	assert book.asks == [(101.0, 9.0), (102.0, 4.0)]
	assert book.timestamp == T2


def test_book_with_an_empty_side_has_no_mid_price(aapl) -> None:
	book = OrderBook(
		BookSnapshot(instrument=aapl, timestamp=T1, bids=[], asks=[BookLevel(101.0, 3.0)])
	)

	assert (book.best_bid, book.mid_price) == (None, None)
	assert book.best_ask == (101.0, 3.0)
