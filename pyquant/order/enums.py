from enum import StrEnum


class OrderStatus(StrEnum):
	PENDING = "pending"
	EXECUTED = "executed"
	CANCELLED = "cancelled"


class OrderSide(StrEnum):
	BUY = "buy"
	SELL = "sell"


class OrderType(StrEnum):
	MARKET = "market"
	LIMIT = "limit"
	STOP = "stop"
	STOP_LIMIT = "stop_limit"


class TimeInForce(StrEnum):
	DAY = "Day"
	GTC = "GTC"
	IOC = "IOC"
	FOK = "FOK"
