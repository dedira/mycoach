"""Fetch operation: read the activities of a date window from Garmin Connect into the store."""

from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from mycoach.activities import Activity
from mycoach.application.settings import data_directory, required_secret, write_lock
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

ORIGINAL_FILE_EXTENSION = "zip"
"""Extension of downloaded original files: Garmin zips the FIT file."""

DEFAULT_WINDOW_DAYS = 28
"""Days fetched when no window is given: the long load window, so a correction made on
the activity platform within it is read again."""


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


def fetch_activities(since: date, until: date, *, download_files: bool) -> FetchedActivities:
    """Fetch the activities of a window, set aside the implausible ones, and store them.

    Args:
        since: First day.
        until: Last day included.
        download_files: Also download the original file of each activity.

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
            if download_files:
                content = source.download_original(activity.source_id)
                store.save_file(activity.source_id, ORIGINAL_FILE_EXTENSION, content)
    return FetchedActivities(
        activities=activities, issues=issues, since=since, until=until, data_dir=data_dir
    )


def fetch_recent_activities() -> FetchedActivities:
    """Fetch the activities of the default window up to today, without their files.

    Returns:
        What was fetched.

    Raises:
        ConfigurationError: The API key is missing.
        ActivitySourceError: The source cannot be reached or refuses the request.
    """
    today = datetime.now().astimezone().date()
    return fetch_activities(
        today - timedelta(days=DEFAULT_WINDOW_DAYS), today, download_files=False
    )
