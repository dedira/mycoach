"""Command `mycoach-open`: open the coach and see what is due.

For now, what is due is the debrief of the recent activities whose effort is unknown,
asked in a single question. The athlete answers with `mycoach-say`.
"""

import argparse
import sys

from mycoach.application.today import due_today
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.debrief import Debrief, answer_word
from mycoach.errors import MyCoachError
from mycoach.load import LoadSummary, SessionLoad

ANSWER_HINT = 'for example: mise run say -- "{example}"'
"""How to answer the debrief from the command line, with the coach's example."""

CANNOT_REACH = (
    "Not asked, an answer cannot be tied to them yet (same sport twice that day, a mixed sport, "
    "or a sport the source did not give):"
)
"""Introduces the activities no answer can reach yet."""

SPORT_UNKNOWN = "sport unknown"
"""Said for an activity whose source gave no sport."""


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
        due = due_today()
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(_debrief(due.summary, due.debrief))
    return EXIT_OK


def _debrief(summary: LoadSummary, debrief: Debrief) -> str:
    """Write the debrief of the activities without effort.

    Args:
        summary: The load up to today.
        debrief: The activities waiting for an effort.

    Returns:
        The activities, then the single question, or a line saying nothing is due.
    """
    days = summary.short.days
    lines: list[str] = []
    if debrief.to_ask:
        lines.append(f"Debrief, activities of the last {days} days without effort:")
        lines.extend(f"  {_activity(session, answer_word(session))}" for session in debrief.to_ask)
    if debrief.cannot_reach:
        lines.append(CANNOT_REACH)
        lines.extend(f"  {_activity(session, None)}" for session in debrief.cannot_reach)
    if debrief.ask is None:
        lines.append(f"Nothing to debrief: no activity of the last {days} days to ask about.")
        return "\n".join(lines)
    hint = ANSWER_HINT.format(example=debrief.ask.example_answer)
    lines.append(f"{debrief.ask.question}, {hint}")
    return "\n".join(lines)


def _activity(session: SessionLoad, word: str | None) -> str:
    """Describe one activity to debrief.

    Args:
        session: The activity's load.
        word: The athlete's word for its sport, when an answer can reach it.

    Returns:
        Its day, sport, duration and, on foot, distance.
    """
    named = SPORT_UNKNOWN if session.sport is None else session.sport
    sport = named if word is None else f"{word} ({named})"
    details = [f"{session.day:%A %Y-%m-%d}", sport]
    if session.duration_minutes is not None:
        details.append(f"{session.duration_minutes:.0f} min")
    if session.distance_km is not None:
        details.append(f"{session.distance_km:.1f} km")
    return ", ".join(details)


if __name__ == "__main__":
    sys.exit(main())
