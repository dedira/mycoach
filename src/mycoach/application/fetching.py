"""Fetch operation: read the activities of a date window from Garmin Connect into the store."""

from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from mycoach.activities import Activity
from mycoach.application.settings import data_directory, required_secret, write_lock
from mycoach.errors import (
    ErrorValues,
    FetchAfterTodayError,
    FetchWindowReversedError,
    FetchWindowTooLongError,
)
from mycoach.quality import QualityIssue, quality_issues
from mycoach.sources.garmin_personal_api import (
    SOURCE_NAME,
    GarminPersonalApiSource,
    parse_activity,
)
from mycoach.store import LocalActivityStore

API_KEY_ENV = "GARMIN_PERSONAL_API_KEY"  # pragma: allowlist secret
"""Environment variable holding the Garmin Connect Personal API key."""

KEY_HINT = "create a key in Garmin Connect settings and put it in the .env file"
"""Where the athlete gets the key and puts it."""

DEFAULT_WINDOW_DAYS = 28
"""Days fetched when no window is given, the last day included: the long load window, so
a correction made on the activity platform within it is read again."""

LONGEST_WINDOW_DAYS = 366
"""Most days one fetch reads, both ends included: a year, leap day too. The coach reads
far less, and a longer window would only load the activity platform."""


class FetchedActivities(BaseModel):
    """The activities of a window, as stored.

    Attributes:
        activities: Activities fetched, oldest first.
        issues: Quality issues per activity identifier, empty for a plausible one.
        since: First day of the window.
        until: Last day of the window.
        data_dir: Where the payloads were written.
    """

    model_config = ConfigDict(frozen=True)

    activities: list[Activity]
    issues: dict[str, list[QualityIssue]]
    since: date
    until: date
    data_dir: Path


def fetch_activities(since: date, until: date) -> FetchedActivities:
    """Fetch the activities of a window, set aside the implausible ones, and store them.

    Args:
        since: First day.
        until: Last day included.

    Returns:
        What was fetched.

    Raises:
        ConfigurationError: The API key is missing.
        ActivitySourceError: The source cannot be reached or refuses the request.
    """
    data_dir = data_directory()
    store = LocalActivityStore(data_dir, SOURCE_NAME, write_lock())
    with GarminPersonalApiSource(required_secret(API_KEY_ENV, KEY_HINT)) as source:
        source.connect()
        payloads = source.fetch_raw_activities(since, until)
        activities = [parse_activity(payload) for payload in payloads]
        issues = {activity.source_id: quality_issues(activity) for activity in activities}
        for payload, activity in zip(payloads, activities, strict=True):
            store.save_payload(activity.source_id, payload, issues[activity.source_id])
    return FetchedActivities(
        activities=activities, issues=issues, since=since, until=until, data_dir=data_dir
    )


class FetchWindow(BaseModel):
    """The days a fetch reads.

    Attributes:
        since: First day.
        until: Last day included.
    """

    model_config = ConfigDict(frozen=True)

    since: date
    until: date


def fetch_window(since: date | None, until: date | None) -> FetchWindow:
    """Complete the days asked for with the default window.

    Args:
        since: First day, or `None` for the default window before the last day.
        until: Last day included, or `None` for today, on the server's clock.

    Returns:
        The window.

    Raises:
        FetchWindowError: The last day is after today, the first day comes after the last
            one, or the window is longer than `LONGEST_WINDOW_DAYS`.
    """
    today = datetime.now().astimezone().date()
    last = until or today
    first = since or last - timedelta(days=DEFAULT_WINDOW_DAYS - 1)
    if last > today:
        raise FetchAfterTodayError(
            f"The last day {last} is after today {today}: no activity yet",
            values=ErrorValues(last=last, today=today),
        )
    if first > last:
        raise FetchWindowReversedError(
            f"The first day {first} comes after the last day {last}: swap or change them",
            values=ErrorValues(first=first, last=last),
        )
    days = (last - first).days + 1
    if days > LONGEST_WINDOW_DAYS:
        raise FetchWindowTooLongError(
            f"The window from {first} to {last} spans {days} days, more than"
            f" {LONGEST_WINDOW_DAYS}: fetch it in parts",
            values=ErrorValues(first=first, last=last, count=days, limit=LONGEST_WINDOW_DAYS),
        )
    return FetchWindow(since=first, until=last)


def missing_measurements(activities: list[Activity]) -> dict[str, int]:
    """Count the activities the source sent without each measurement.

    Args:
        activities: The activities fetched.

    Returns:
        How many lack each measurement, by field name, for the fields at least one
        lacks, the most often missing first.
    """
    gaps = Counter(field for activity in activities for field in activity.missing_fields())
    return dict(gaps.most_common())
