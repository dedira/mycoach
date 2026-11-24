"""Command `mycoach-open`: open the coach and see what is due.

For now, what is due is the debrief of the recent activities whose effort is unknown,
asked in a single question. The athlete answers with `mycoach-say`.
"""

import argparse
import sys

from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.cli.training import current_summary
from mycoach.debrief import pending_debriefs
from mycoach.errors import MyCoachError
from mycoach.load import LoadSummary, SessionLoad

EFFORT_QUESTION = (
    "How hard did each one feel, from 1 (very easy) to 10 (maximal)? Answer in one message"
)
"""The single question of the debrief, on the athlete's own 0 to 10 scale."""

EXAMPLE_EFFORT = 5
"""Effort shown in the example answer, the middle of the scale."""


def main(argv: list[str] | None = None) -> int:
    """Show what is due when the athlete opens the coach.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    argparse.ArgumentParser(
        prog="mycoach-open", description="Open the coach and see what is due."
    ).parse_args(argv)
    try:
        summary = current_summary()
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(_debrief(summary))
    return EXIT_OK


def _debrief(summary: LoadSummary) -> str:
    """Write the debrief of the activities without effort.

    Args:
        summary: The load up to today.

    Returns:
        The activities and the single question, or a line saying nothing is due.
    """
    pending = pending_debriefs(summary)
    if not pending:
        days = summary.short.days
        return f"Nothing to debrief: every session of the last {days} days has an effort."
    lines = [f"Debrief, sessions of the last {summary.short.days} days without effort:"]
    lines.extend(f"  {_activity(session)}" for session in pending)
    newest = pending[0]
    lines.append(
        f'{EFFORT_QUESTION}, for example: mise run say -- "{newest.sport} du '
        f'{newest.day.day} : RPE {EXAMPLE_EFFORT}"'
    )
    return "\n".join(lines)


def _activity(session: SessionLoad) -> str:
    """Describe one activity to debrief.

    Args:
        session: The activity's load.

    Returns:
        Its day, sport, duration and, on foot, distance.
    """
    details = [f"{session.day:%A %Y-%m-%d}", f"{session.sport}"]
    if session.duration_minutes is not None:
        details.append(f"{session.duration_minutes:.0f} min")
    if session.distance_km is not None:
        details.append(f"{session.distance_km:.1f} km")
    return ", ".join(details)


if __name__ == "__main__":
    sys.exit(main())
