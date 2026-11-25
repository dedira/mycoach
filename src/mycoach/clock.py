"""Times of day as athletes write them in their files: "18:00", "18h00" or "18h".

One grammar for every private file. A number, a time with seconds or a time zone is
refused, so a typo never becomes a wrong time.
"""

import re
from datetime import time
from typing import Annotated

from pydantic import BeforeValidator, PlainSerializer

CLOCK_TIME = re.compile(r"(?P<hour>[01]?\d|2[0-3])(?:[:h](?P<minute>[0-5]\d)|h)")
"""A time of day: hours, then ":" or "h" and two-digit minutes, or "h" alone on the hour."""


def parse_clock_time(value: object) -> time:
    """Read a time of day written "18:00", "18h00" or "18h".

    Args:
        value: The raw value from the file, or a time already read by code.

    Returns:
        The time, without time zone.

    Raises:
        ValueError: The value is not text or a time without time zone, or not a time of
            day.
    """
    if isinstance(value, time) and value.tzinfo is None:
        return value
    match = CLOCK_TIME.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValueError(f"{value!r} is not a time of day such as 18:00")
    return time(int(match["hour"]), int(match["minute"] or 0))


CLOCK_FORMAT = "%H:%M"
"""How a time of day is written back to a file, so it reads again."""


def format_clock_time(value: time) -> str:
    """Write a time of day the way the athlete's files hold it.

    Args:
        value: The time.

    Returns:
        Hours and minutes, such as "18:00".
    """
    return value.strftime(CLOCK_FORMAT)


ClockTime = Annotated[
    time,
    BeforeValidator(parse_clock_time),
    PlainSerializer(format_clock_time, return_type=str, when_used="json"),
]
"""A time of day field read with `parse_clock_time` and written as "18:00"."""
