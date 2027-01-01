import pytest

from pyquant.broker.commission import Commission, FixedCommission, PercentageCommission
from pyquant.orders import Order, OrderSide


@pytest.mark.parametrize(
	("commission", "buy_fee", "sell_fee"),
	[
		pytest.param(PercentageCommission(0.002), 2.0, 2.0, id="same percentage"),
		pytest.param(PercentageCommission(0.002, 0.0), 2.0, 0.0, id="free to sell"),
		pytest.param(FixedCommission(3.0), 3.0, 3.0, id="same fee"),
		pytest.param(FixedCommission(3.0, 1.0), 3.0, 1.0, id="lower fee to sell"),
	],
)
def test_selling_costs_the_same_as_buying_unless_given(
	aapl, commission: Commission, buy_fee, sell_fee
) -> None:
	fees = [
		commission.calculate(Order(instrument=aapl, side=side, quantity=10.0), 100.0)
		for side in (OrderSide.BUY, OrderSide.SELL)
	]

	assert fees == pytest.approx([buy_fee, sell_fee])
