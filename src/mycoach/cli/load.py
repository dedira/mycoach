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
from mycoach.load import (
    EffortSource,
    LoadSummary,
    SessionLoad,
    UnassignedReason,
    WindowTotals,
    load_summary,
)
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
    heart_rate_path = Path(os.environ.get(HEART_RATE_ENV, DEFAULT_HEART_RATE))
    try:
        payloads = LocalActivityStore(data_dir, SOURCE_NAME).plausible_payloads()
        summary = load_summary(
            [parse_activity(payload) for payload in payloads],
            LocalJournal(data_dir).facts(),
            HeartRateProfile.load(heart_rate_path),
            LoadRules.load(rules_directory()),
            datetime.now().astimezone().date(),
        )
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(summary.model_dump_json(indent=2) if arguments.json else _text(summary, heart_rate_path))
    return EXIT_OK


def _text(summary: LoadSummary, heart_rate_path: Path) -> str:
    """Write the summary for a person.

    Args:
        summary: The summary.
        heart_rate_path: Where the heart rate profile is read from.

    Returns:
        Lines: the sessions, the totals of each window, the spikes.
    """
    lines = [f"Load up to {summary.day:%A %Y-%m-%d}"]
    if not summary.heart_rate_profile_known:
        lines.append(f"Heart rate cross-check off: no profile in {heart_rate_path}")
    lines.append(f"Sessions of the last {summary.long.days} days:")
    lines.extend(f"  {_session(session)}" for session in summary.sessions)
    lines.extend(_window(totals) for totals in (summary.short, summary.long))
    for spike in summary.spikes:
        lines.append(
            f"Spike: {spike.day} run of {spike.distance_km:.1f} km, longest run before it "
            f"{spike.previous_longest_km:.1f} km"
        )
    for report in summary.unassigned_reports:
        why = (
            "a sport of the mixed family is never tied to a recorded activity"
            if report.reason is UnassignedReason.MIXED_SPORT
            else f"it fits {report.candidates} sessions of that day"
        )
        lines.append(f"Report of {report.day} ({report.sport or 'no sport'}) not counted: {why}")
    if summary.undated_reports:
        lines.append(
            "Reported sessions without a day since the journal began, not counted: "
            f"{summary.undated_reports}"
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
        session.sport or f"sport {UNKNOWN}",
        session.origin,
        f"{_number(session.duration_minutes, ' min')}",
        effort,
        f"sRPE {_number(session.systemic_load)}",
        f"TRIMP {_number(session.trimp)}"
        + (
            " (average heart rate outside the profile)"
            if session.heart_rate_outside_profile
            else ""
        ),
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
        f"{totals.sessions_without_sport} without sport; "
        f"on foot {totals.foot_sessions} sessions, {totals.foot_minutes:.0f} min "
        f"({totals.foot_sessions_without_duration} without), {totals.foot_distance_km:.1f} km "
        f"({totals.foot_sessions_without_distance} without), "
        f"+{totals.foot_elevation_gain_m:.0f} m -{totals.foot_elevation_loss_m:.0f} m "
        f"({totals.foot_sessions_without_elevation} without)"
    )


if __name__ == "__main__":
    sys.exit(main())
