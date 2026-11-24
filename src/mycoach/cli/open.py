"""Command `mycoach-open`: open the coach and see what is due.

For now, what is due is the debrief of the recent activities whose effort is unknown,
asked in a single question. The athlete answers with `mycoach-say`.
"""

import argparse
import sys

from mycoach.activities import SportFamily
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.cli.training import current_summary
from mycoach.debrief import Debrief, pending_debriefs
from mycoach.errors import MyCoachError
from mycoach.facts import MAX_EFFORT, MIN_EFFORT
from mycoach.load import LoadSummary, SessionLoad

EFFORT_QUESTION = (
    f"How hard did each one feel, from {MIN_EFFORT} to {MAX_EFFORT}? Answer in one message"
)
"""The single question of the debrief, on the scale the coach records."""

EXAMPLE_EFFORT = (MIN_EFFORT + MAX_EFFORT) // 2
"""Effort shown in the example answer, the middle of the scale."""

ANSWER_WORDS = {
    SportFamily.RUNNING: "course",
    SportFamily.HIKING: "rando",
    SportFamily.CYCLING: "vélo",
    SportFamily.STRENGTH: "muscu",
    SportFamily.SWIMMING: "natation",
}
"""Word the athlete can use for each sport family that an answer can reach, one the
extraction instructions map to a sport of that family."""

EXAMPLE_ANSWER = "{sport} du {day} : RPE {effort}"
"""Shape of the example answer, in the athlete's language: sport word, day of month."""

CANNOT_REACH = (
    "Not asked, an answer cannot be tied to them yet (same sport twice that day, or a mixed sport):"
)
"""Introduces the activities no answer can reach yet."""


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
    print(_debrief(summary, pending_debriefs(summary)))
    return EXIT_OK


def example_answer(session: SessionLoad) -> str:
    """Write an answer the coach understands for one activity.

    Args:
        session: An activity an answer can reach.

    Returns:
        The example, such as "vélo du 4 : RPE 5".
    """
    family = SportFamily(str(session.sport_family))
    return EXAMPLE_ANSWER.format(
        sport=ANSWER_WORDS[family], day=session.day.day, effort=EXAMPLE_EFFORT
    )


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
        lines.extend(f"  {_activity(session)}" for session in debrief.to_ask)
    if debrief.cannot_reach:
        lines.append(CANNOT_REACH)
        lines.extend(f"  {_activity(session)}" for session in debrief.cannot_reach)
    if not debrief.to_ask:
        lines.append(f"Nothing to debrief: no activity of the last {days} days to ask about.")
        return "\n".join(lines)
    example = example_answer(debrief.to_ask[0])
    lines.append(f'{EFFORT_QUESTION}, for example: mise run say -- "{example}"')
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
