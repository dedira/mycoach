"""Times of day as athletes write them in their files: "18:00", "18h00" or "18h".

One grammar for every private file. A number, a time with seconds or a time zone is
refused, so a typo never becomes a wrong time.
"""

import re
from datetime import time
from typing import Annotated

from pydantic import BeforeValidator

CLOCK_TIME = re.compile(r"(?P<hour>[01]?\d|2[0-3])(?:[:h](?P<minute>[0-5]\d)|h)")
"""A time of day: hours, then ":" or "h" and two-digit minutes, or "h" alone on the hour."""


def parse_clock_time(value: object) -> time:
    """Read a time of day written "18:00", "18h00" or "18h".

    Args:
        value: The raw value from the file.

    Returns:
        The time, without time zone.

    Raises:
        ValueError: The value is not text, or not a time of day.
    """
    match = CLOCK_TIME.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValueError(f"{value!r} is not a time of day such as 18:00")
    return time(int(match["hour"]), int(match["minute"] or 0))


ClockTime = Annotated[time, BeforeValidator(parse_clock_time)]
"""A time of day field read with `parse_clock_time`."""
