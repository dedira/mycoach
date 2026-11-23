"""Command line entry point: fetch activities from Garmin Connect into the local store."""

import argparse
import os
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from mycoach.activities import Activity
from mycoach.errors import ConfigurationError, MyCoachError
from mycoach.quality import QualityIssue, quality_issues
from mycoach.sources.garmin_personal_api import (
    SOURCE_NAME,
    GarminPersonalApiSource,
    parse_activity,
)
from mycoach.store import LocalActivityStore

DEFAULT_WINDOW_DAYS = 28
"""Days fetched when no start date is given: four weeks, enough to see a training block."""

DATA_DIR_ENV = "MYCOACH_DATA_DIR"
"""Environment variable overriding the data directory."""

DEFAULT_DATA_DIR = Path("data")
"""Data directory used when the environment variable is not set. Ignored by git."""

API_KEY_ENV = "GARMIN_PERSONAL_API_KEY"
"""Environment variable holding the Garmin Connect Personal API key."""

ORIGINAL_FILE_EXTENSION = "zip"
"""Extension of downloaded original files: Garmin zips the FIT file."""

EXIT_OK = 0
"""Process exit code when the fetch succeeds."""

EXIT_ERROR = 1
"""Process exit code when the fetch fails."""


def main(argv: list[str] | None = None) -> int:
    """Fetch activities in a date window, store them and print a summary.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    arguments = _parse_arguments(argv)
    data_dir = Path(os.environ.get(DATA_DIR_ENV, DEFAULT_DATA_DIR))
    store = LocalActivityStore(data_dir, SOURCE_NAME)
    try:
        with GarminPersonalApiSource(_read_api_key()) as source:
            source.connect()
            payloads = source.fetch_raw_activities(arguments.since, arguments.until)
            activities = [parse_activity(payload) for payload in payloads]
            issues = {activity.source_id: quality_issues(activity) for activity in activities}
            for payload, activity in zip(payloads, activities, strict=True):
                store.save_payload(activity.source_id, payload, issues[activity.source_id])
                if arguments.download_files:
                    content = source.download_original(activity.source_id)
                    store.save_file(activity.source_id, ORIGINAL_FILE_EXTENSION, content)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    _print_summary(activities, issues, arguments.since, arguments.until, data_dir)
    return EXIT_OK


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line.

    Args:
        argv: Arguments to parse, `sys.argv[1:]` when `None`.

    Returns:
        Parsed arguments with `since`, `until` and `download_files`.
    """
    today = date.today()
    parser = argparse.ArgumentParser(
        prog="mycoach-fetch",
        description="Fetch Garmin Connect activities into the local data directory.",
    )
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        default=today - timedelta(days=DEFAULT_WINDOW_DAYS),
        help=f"first day, YYYY-MM-DD (default: {DEFAULT_WINDOW_DAYS} days ago)",
    )
    parser.add_argument(
        "--until",
        type=date.fromisoformat,
        default=today,
        help="last day included, YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--download-files",
        action="store_true",
        help="also download the original file of each activity (FIT, zipped)",
    )
    arguments = parser.parse_args(argv)
    if arguments.since > arguments.until:
        parser.error("--since must not be after --until")
    return arguments


def _read_api_key() -> str:
    """Read the personal API key from the environment.

    Returns:
        The key, stripped of surrounding whitespace.

    Raises:
        ConfigurationError: The variable is missing or empty.
    """
    api_key = os.environ.get(API_KEY_ENV, "").strip()
    if not api_key:
        raise ConfigurationError(
            f"{API_KEY_ENV} is not set: create a key in Garmin Connect settings "
            "and put it in the .env file"
        )
    return api_key


def _print_summary(
    activities: list[Activity],
    issues: dict[str, list[QualityIssue]],
    since: date,
    until: date,
    data_dir: Path,
) -> None:
    """Print one line per activity, the activities set aside, then the measurement gaps.

    Args:
        activities: Activities fetched, oldest first.
        issues: Quality issues per activity identifier.
        since: First day of the window.
        until: Last day of the window.
        data_dir: Where the payloads were written.
    """
    print(f"{len(activities)} activities from {since} to {until}, saved under {data_dir}")
    for activity in activities:
        print(_summary_line(activity))
    set_aside = [activity for activity in activities if issues[activity.source_id]]
    if set_aside:
        print(f"\n{len(set_aside)} activities set aside in quarantine (implausible measurements):")
        for activity in set_aside:
            reasons = ", ".join(issues[activity.source_id])
            day = f"{activity.start_local:%Y-%m-%d}"
            print(f"  {day} {activity.source_id} {activity.sport}: {reasons}")
    gaps = Counter(field for activity in activities for field in activity.missing_fields())
    if gaps:
        print("\nMissing measurements (activities without the field):")
        for field, count in gaps.most_common():
            print(f"  {field}: {count}")


def _summary_line(activity: Activity) -> str:
    """Format one activity on a single line.

    Args:
        activity: The activity to show.

    Returns:
        Date, sport, duration, distance, elevation gain and average heart rate.
    """
    hours, remainder = divmod(int(activity.duration_s), 3600)
    duration = f"{hours}h{remainder // 60:02d}"
    distance = "-" if activity.distance_m is None else f"{activity.distance_m / 1000:.1f} km"
    gain = "-" if activity.elevation_gain_m is None else f"{activity.elevation_gain_m:.0f} m D+"
    heart_rate = "-" if activity.average_hr_bpm is None else f"{activity.average_hr_bpm:.0f} bpm"
    start = activity.start_local.strftime("%Y-%m-%d %H:%M")
    return f"{start}  {activity.sport:<22} {duration:>6} {distance:>9} {gain:>9} {heart_rate:>8}"


if __name__ == "__main__":
    sys.exit(main())
