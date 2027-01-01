import pytest

from pyquant.market.instrument import ETF, ForexPair, Future, Instrument, Option, OptionType, Stock


@pytest.mark.parametrize(
	("instrument", "multiplier"),
	[
		(Stock(symbol="AAPL"), 1.0),
		(ETF(symbol="SPY"), 1.0),
		(ForexPair(symbol="EURUSD", lot_size=1_000.0), 1_000.0),
		(Future(symbol="ES", contract_size=50.0), 50.0),
		(
			Option(
				symbol="AAPL-C",
				contract_size=100.0,
				underlying="AAPL",
				strike=190.0,
				option_type=OptionType.CALL,
			),
			100.0,
		),
	],
	ids=lambda value: value.symbol if isinstance(value, Instrument) else None,
)
def test_multiplier_is_the_size_of_one_unit(instrument: Instrument, multiplier: float) -> None:
	assert instrument.multiplier == pytest.approx(multiplier)
