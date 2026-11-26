"""Command `mycoach-fetch`: fetch activities from Garmin Connect into the local store."""

import argparse
import sys
from collections import Counter
from datetime import date, timedelta

from mycoach.activities import Activity
from mycoach.application.fetching import FetchedActivities, fetch_activities
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.errors import MyCoachError

DEFAULT_WINDOW_DAYS = 28
"""Days fetched when no start date is given: four weeks, enough to see a training block."""


def main(argv: list[str] | None = None) -> int:
    """Fetch activities in a date window, store them and print a summary.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    arguments = _parse_arguments(argv)
    try:
        fetched = fetch_activities(
            arguments.since, arguments.until, download_files=arguments.download_files
        )
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    _print_summary(fetched)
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


def _print_summary(fetched: FetchedActivities) -> None:
    """Print one line per activity, the activities set aside, then the measurement gaps.

    Args:
        fetched: What was fetched.
    """
    activities, issues = fetched.activities, fetched.issues
    print(
        f"{len(activities)} activities from {fetched.since} to {fetched.until}, "
        f"saved under {fetched.data_dir}"
    )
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
