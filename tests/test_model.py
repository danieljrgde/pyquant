from datetime import date

import numpy as np
import pandas as pd
import pytest
from pandas import Timestamp

from pyquant.events import Event


@pytest.mark.parametrize(
	"time",
	[
		"2024-01-02",
		"2024-01-02 00:00",
		date(2024, 1, 2),
		Timestamp("2024-01-02").to_pydatetime(),
		np.datetime64("2024-01-02"),
		Timestamp("2024-01-02"),
	],
)
def test_time_can_be_written_in_any_clear_way(time: object) -> None:
	assert Event.model_validate({"timestamp": time}).timestamp == Timestamp("2024-01-02")


def test_time_zone_is_kept() -> None:
	time = Timestamp("2024-01-02 09:30", tz="America/New_York")

	assert Event(timestamp=time).timestamp.tz == time.tz
	assert Event.model_validate({"timestamp": "2024-01-02 09:30-05:00"}).timestamp == time


@pytest.mark.parametrize(
	("time", "message"),
	[
		pytest.param(0, "is a number", id="row number"),
		pytest.param(np.int64(3), "is a number", id="numpy row number"),
		pytest.param(1_704_153_600.0, "unit='s'", id="seconds"),
		pytest.param("01/02/2024", "isn't a clear time", id="January or February"),
		pytest.param("yesterday", "isn't a clear time", id="words"),
		pytest.param(pd.NaT, "timestamp", id="missing"),
		pytest.param(None, "timestamp", id="none"),
	],
)
def test_unclear_time_is_refused(time: object, message: str) -> None:
	with pytest.raises(ValueError, match=message):
		Event.model_validate({"timestamp": time})
