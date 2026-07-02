from enum import StrEnum


class Currency(StrEnum):
	"""ISO 4217 currency codes. Values compare equal to their string representation."""

	USD = "USD"
	EUR = "EUR"
	GBP = "GBP"
	JPY = "JPY"
	CHF = "CHF"
	CAD = "CAD"
	AUD = "AUD"
