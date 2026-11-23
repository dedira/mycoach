"""Command `mycoach-load`: show the training load up to today, channel by channel.

Reads the activities fetched from Garmin, the facts recorded from the athlete's messages,
the coaching rules and, when the athlete wrote it, the private heart rate profile.
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory, rules_directory
from mycoach.errors import MyCoachError
from mycoach.heart_rate import HeartRateProfile
from mycoach.journal import LocalJournal
from mycoach.load import EffortSource, LoadSummary, SessionLoad, WindowTotals, load_summary
from mycoach.rules import LoadRules
from mycoach.sources.garmin_personal_api import SOURCE_NAME, parse_activity
from mycoach.store import LocalActivityStore

HEART_RATE_ENV = "MYCOACH_HEART_RATE"
"""Environment variable overriding the heart rate profile file."""

DEFAULT_HEART_RATE = Path("private/heart_rate.json")
"""Heart rate profile used when the environment variable is not set."""

UNKNOWN = "unknown"
"""Shown for a value the data does not give."""


def main(argv: list[str] | None = None) -> int:
    """Compute and print the load up to today.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-load", description="Show the training load up to today."
    )
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    arguments = parser.parse_args(argv)
    data_dir = data_directory()
    try:
        payloads = LocalActivityStore(data_dir, SOURCE_NAME).plausible_payloads()
        summary = load_summary(
            [parse_activity(payload) for payload in payloads],
            LocalJournal(data_dir).facts(),
            HeartRateProfile.load(Path(os.environ.get(HEART_RATE_ENV, DEFAULT_HEART_RATE))),
            LoadRules.load(rules_directory()),
            datetime.now().astimezone().date(),
        )
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(summary.model_dump_json(indent=2) if arguments.json else _text(summary))
    return EXIT_OK


def _text(summary: LoadSummary) -> str:
    """Write the summary for a person.

    Args:
        summary: The summary.

    Returns:
        Lines: the sessions, the totals of each window, the spikes.
    """
    lines = [f"Load up to {summary.day:%A %Y-%m-%d}"]
    if not summary.heart_rate_profile_known:
        lines.append(f"Heart rate cross-check off: no profile in {DEFAULT_HEART_RATE}")
    lines.append(f"Sessions of the last {summary.long.days} days:")
    lines.extend(f"  {_session(session)}" for session in summary.sessions)
    lines.extend(_window(totals) for totals in (summary.short, summary.long))
    for spike in summary.spikes:
        lines.append(
            f"Spike: {spike.day} run of {spike.distance_km:.1f} km, longest run before it "
            f"{spike.previous_longest_km:.1f} km"
        )
    if summary.runs_without_reference:
        lines.append(
            "Runs not checked for a spike, no earlier run in the look-back window: "
            f"{', '.join(summary.runs_without_reference)}"
        )
    return "\n".join(lines)


def _number(value: float | None, unit: str = "") -> str:
    """Show a number, or say it is unknown.

    Args:
        value: The number, None when unknown.
        unit: Unit after the number.

    Returns:
        The number as shown.
    """
    return UNKNOWN if value is None else f"{value:.0f}{unit}"


def _session(session: SessionLoad) -> str:
    """Describe one session on a line.

    Args:
        session: The session.

    Returns:
        Day, sport, origin, duration, effort, sRPE, TRIMP and exposure on foot.
    """
    effort = (
        f"effort {UNKNOWN}"
        if session.effort is None
        else f"effort {session.effort} ({session.effort_source})"
    )
    if session.effort_source is EffortSource.LEVEL:
        effort += f", range {session.lowest_effort}-{session.highest_effort}"
    parts = [
        f"{session.day}",
        session.sport,
        session.origin,
        f"{_number(session.duration_minutes, ' min')}",
        effort,
        f"sRPE {_number(session.systemic_load)}",
        f"TRIMP {_number(session.trimp)}",
    ]
    if session.on_foot:
        parts.append(
            f"{_number(session.distance_km, ' km')} "
            f"+{_number(session.elevation_gain_m, ' m')} -{_number(session.elevation_loss_m, ' m')}"
        )
    return ", ".join(parts)


def _window(totals: WindowTotals) -> str:
    """Describe the totals of one window.

    Args:
        totals: The totals.

    Returns:
        The line.
    """
    return (
        f"Last {totals.days} days: {totals.sessions} sessions; "
        f"sRPE rated {totals.rated_load:.0f}, from levels {totals.level_load:.0f} "
        f"(up to {totals.level_load_highest:.0f}), {totals.sessions_without_load} without; "
        f"TRIMP {totals.trimp:.0f}, {totals.sessions_without_trimp} without; "
        f"on foot {totals.foot_minutes:.0f} min, {totals.foot_distance_km:.1f} km, "
        f"+{totals.foot_elevation_gain_m:.0f} m, -{totals.foot_elevation_loss_m:.0f} m"
    )


if __name__ == "__main__":
    sys.exit(main())
