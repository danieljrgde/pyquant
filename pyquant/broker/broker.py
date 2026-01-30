from pyquant.broker.commission import Commission
from pyquant.broker.slippage import Slippage
from pyquant.broker.spread import Spread
from pyquant.order import Order, OrderStatus
from pyquant.trade import Trade


class Broker:
	def __init__(self, spread: Spread, slippage: Slippage, commissions: list[Commission], min_order_size: int = 1):
		self.spread = spread
		self.slippage = slippage
		self.commissions = commissions
		self.min_order_size = min_order_size

		# Tracking
		self.orders: list[Order] = []
		self.trades: list[Trade] = []

	def place_orders(self, orders: list[Order]) -> None:
		for order in orders:
			if order.quantity < self.min_order_size:
				order.cancel()
			else:
				self.orders.append(order)

	def execute_orders(self, ohlcv: dict, cash: float, holdings: dict[str, float]) -> list[Trade]:
		executed_trades = []
		for order in self.orders:
			if order.status != OrderStatus.PENDING:
				continue
			if order.is_expired(ohlcv["date"]):
				order.cancel()
				continue

			# Obtain execution price
			bid_price, ask_price = self.spread.get_bid_ask(order.symbol, ohlcv)
			execution_price, slippage = self.slippage.apply(order, bid_price, ask_price)

			# Calculate commissions
			commissions = {c.__class__.__name__: c.calculate_commission(order, execution_price) for c in self.commissions}
			total_commissions = sum(commissions.values())

			if order.is_executable(cash, holdings, execution_price, total_commissions):
				# Execute the order and generate a trade
				order.execute()
				trade = Trade(
					order,
					execution_price,
					order.quantity,
					ohlcv["date"],
					commissions=commissions,
					total_commissions=total_commissions,
				)
				self.trades.append(trade)
				executed_trades.append(trade)

		return executed_trades
