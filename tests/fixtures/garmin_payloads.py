"""Moving a recorded Garmin payload to another day and number, as anonymised fixtures are.

The anonymisation script gives each recorded activity a fake identifier, a name from its
sport and number, and moves its dates; a scenario that needs a recorded activity on
another day moves it the same way, so its dates and timestamp stay consistent.
"""

from datetime import datetime, timedelta
from typing import Any

DATE_FIELDS = ("startTimeLocal", "startTimeGMT", "endTimeGMT")
"""Text timestamps moved with the activity."""

TIMESTAMP_FIELD = "beginTimestamp"
"""Start of the activity in milliseconds, moved with it."""

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
"""Format of Garmin text timestamps."""

FAKE_ID_BASE = 900_000_000
"""Base of fake activity identifiers, far from real ones."""

MILLISECONDS_PER_SECOND = 1000
"""Milliseconds in one second, for the start timestamp."""


def start_of(payload: dict[str, Any]) -> datetime:
    """Read when a payload's activity started, in local time.

    Args:
        payload: The payload.

    Returns:
        Its local start.
    """
    return datetime.strptime(payload["startTimeLocal"], TIMESTAMP_FORMAT)


def moved(payload: dict[str, Any], shift: timedelta, number: int) -> dict[str, Any]:
    """Move a payload's dates and give it a fake identifier and name from its number.

    Args:
        payload: The payload, its identifying fields already removed.
        shift: How far its dates move.
        number: Its fixture number, which makes its identifier and name.

    Returns:
        The moved payload; the given one is left as it is.
    """
    result = dict(payload)
    result["activityId"] = FAKE_ID_BASE + number
    result["activityName"] = f"{payload['activityType']['typeKey']} activity {number}"
    for field in DATE_FIELDS:
        if field in payload:
            when = datetime.strptime(payload[field], TIMESTAMP_FORMAT) + shift
            result[field] = when.strftime(TIMESTAMP_FORMAT)
    if TIMESTAMP_FIELD in payload:
        result[TIMESTAMP_FIELD] = payload[TIMESTAMP_FIELD] + int(
            shift.total_seconds() * MILLISECONDS_PER_SECOND
        )
    return result
