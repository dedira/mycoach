"""Unit tests for reading a time of day from a private file."""

import datetime as dt
from datetime import time

import pytest

from mycoach.clock import parse_clock_time


@pytest.mark.parametrize("written", ["18h00", "18:00", " 18:00 ", "18h"])
def test_both_spellings_give_the_same_time(written: str) -> None:
    """A time written with "h" or ":" is the same time, without time zone."""
    parsed = parse_clock_time(written)

    assert parsed == time(18, 0)
    assert parsed.tzinfo is None


@pytest.mark.parametrize(
    "written",
    [
        "6pm",
        "25:00",
        "18h5",
        "18:",
        "24h",
        "evening",
        "18:00:00",
        "18:00Z",
        "18:00+02:00",
        64800,
        18.5,
        None,
    ],
)
def test_anything_else_is_refused(written: object) -> None:
    """Numbers, seconds, time zones and words are refused, never read as a time."""
    with pytest.raises(ValueError, match="time of day"):
        parse_clock_time(written)


def test_a_time_read_by_code_is_kept_but_not_with_a_time_zone() -> None:
    """A time already built by code passes; one with a time zone does not."""
    assert parse_clock_time(time(21, 0)) == time(21, 0)
    with pytest.raises(ValueError, match="time of day"):
        parse_clock_time(time(21, 0, tzinfo=dt.UTC))
