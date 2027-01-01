"""Shared base for the validated data types."""

from enum import Enum
from numbers import Number
from typing import Annotated

import pandas as pd
from pydantic import BaseModel, BeforeValidator, ConfigDict


def _to_timestamp(value: object) -> object:
	match value:
		case pd.Timestamp():
			return value
		case Number():
			raise ValueError(
				f"{value} is a number, not a time. If it's a row number, use the column with the "
				"dates instead. If it counts seconds, convert it with pd.to_datetime(..., unit='s')."
			)
		case str():
			try:
				# Only this format, because 01/02/2024 can mean January or February
				return pd.to_datetime(value, format="ISO8601")
			except ValueError as error:
				raise ValueError(
					f"{value!r} isn't a clear time. Write it like 2024-01-31 or 2024-01-31 14:30, "
					"or convert it with pd.to_datetime(..., format=...)."
				) from error
		case _:
			return pd.Timestamp(value)  # ty: ignore[invalid-argument-type]


# Accepts a Timestamp, datetime, date, or text like 2024-01-31 14:30
Timestamp = Annotated[pd.Timestamp, BeforeValidator(_to_timestamp)]


class Model(BaseModel):
	"""Base for all data types. Rejects unknown fields and NaN or infinite numbers.

	Values are validated on creation only, so the engine can update them cheaply.
	"""

	model_config = ConfigDict(
		arbitrary_types_allowed=True,
		allow_inf_nan=False,
		extra="forbid",
	)

	@classmethod
	def column_names(cls) -> list[str]:
		"""The keys of to_dict(), so that a table without rows still has its columns."""
		return ["symbol" if name == "instrument" else name for name in cls.model_fields]

	def to_dict(self) -> dict[str, object]:
		"""Flatten to a table row: instruments become symbols, enums their values."""
		row: dict[str, object] = {}
		for name in type(self).model_fields:
			value = getattr(self, name)
			if name == "instrument":
				row["symbol"] = value.symbol
			elif isinstance(value, Enum):
				row[name] = value.value
			else:
				row[name] = value
		return row
