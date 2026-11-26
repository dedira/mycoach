"""Command `mycoach-plan`: propose a week, or show the planned week and its checks.

`propose` asks the reasoning model for the coached sessions around the fixed
commitments, checks every proposal with the guardrails, and stores only a week that
passes; a rejected proposal is never shown. `show` prints the latest stored week, day
by day, with the result of every guardrail.
"""

import argparse
import sys
from enum import StrEnum

from mycoach.application.plans import (
    ChangedInput,
    CheckedPlan,
    Week,
    planned_week,
    propose_next_week,
)
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.errors import MyCoachError
from mycoach.guardrails import when
from mycoach.planning import Proposal
from mycoach.week_plan import PlannedCommitment, PlannedSession

CHANGED_WORDS = {
    ChangedInput.MEMORY: "memory",
    ChangedInput.FACTS: "recorded facts",
    ChangedInput.ACTIVITIES: "activities",
}
"""How each input that changed meanwhile is named to the athlete."""


class Action(StrEnum):
    """What the command does."""

    SHOW = "show"
    PROPOSE = "propose"


def main(argv: list[str] | None = None) -> int:
    """Propose or show a week.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code: an error when the week shown breaks a rule, when no
        proposal passed, or when a change made while it was proposed makes it break one.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-plan", description="Propose a week, or show the planned week."
    )
    parser.add_argument("action", choices=list(Action), help="propose a week, or show it")
    parser.add_argument(
        "--week",
        choices=list(Week),
        default=Week.CURRENT,
        help="which week; only next week can be proposed",
    )
    arguments = parser.parse_args(argv)
    week = Week(arguments.week)
    is_proposal = Action(arguments.action) is Action.PROPOSE
    if is_proposal and week is not Week.NEXT:
        print(
            "error: only next week can be proposed, since what is already done this week "
            "would not count: use --week next",
            file=sys.stderr,
        )
        return EXIT_ERROR
    try:
        if is_proposal:
            return _propose()
        return _show(week)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR


def _show(week: Week) -> int:
    """Print the latest plan of a week and its checks.

    Args:
        week: Which week.

    Returns:
        Process exit code.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    planned = planned_week(week)
    if planned.checked is None:
        print(f"No plan for the week of {planned.week_start:%A %Y-%m-%d} yet.")
        return EXIT_OK
    print(_text(planned.checked))
    return EXIT_OK if planned.checked.report.passes else EXIT_ERROR


def _propose() -> int:
    """Ask the coach for next week and print what came of it.

    Returns:
        Process exit code.

    Raises:
        MyCoachError: A file, a rule, a card or the model cannot be read or called.
    """
    outcome = propose_next_week()
    print(_attempts(outcome.proposal))
    changed = ", ".join(CHANGED_WORDS[kind] for kind in outcome.changed_inputs)
    if outcome.refused is not None:
        print(f"Not stored: your {changed} changed while the week was proposed, and it now breaks:")
        print("\n".join(f"  {when(f)}: {f.reason} ({f.check})" for f in outcome.refused.violations))
        print("Ask again for a week that takes the change into account.")
        return EXIT_ERROR
    if outcome.checked is None:
        return EXIT_ERROR
    if outcome.changed_inputs:
        print(
            f"Your {changed} changed while the week was proposed: checked again, it still passes."
        )
    print(_text(outcome.checked))
    return EXIT_OK


def _attempts(proposal: Proposal) -> str:
    """Say how many proposals it took, and what the rejected ones broke, never their sessions.

    Args:
        proposal: The outcome.

    Returns:
        One line per rejected proposal, then the result.
    """
    lines = [
        f"Proposal {number} rejected: "
        + "; ".join(f"{when(v)} {v.check}" for v in attempt.violations)
        for number, attempt in enumerate(proposal.attempts, 1)
        if attempt.violations
    ]
    if proposal.plan is None:
        lines.append(f"No week passed the rules after {len(proposal.attempts)} proposals.")
    return "\n".join(lines)


def _text(checked: CheckedPlan) -> str:
    """Write the plan and its checks for a person.

    Args:
        checked: The plan and its guardrail report.

    Returns:
        The week day by day, its rationale, then the checks.
    """
    stored, report = checked.stored, checked.report
    plan = stored.plan
    lines = [
        f"Week of {plan.week_start:%A %Y-%m-%d}, version {stored.version} by {stored.author}",
        plan.rationale,
    ]
    for day in plan.days():
        fixed = [c for c in plan.commitments if c.day == day]
        coached = [s for s in plan.sessions if s.day == day]
        lines.append(f"{day:%A %Y-%m-%d}{': rest' if not fixed and not coached else ''}")
        lines.extend(f"  {_commitment(c)}" for c in fixed)
        lines.extend(f"  {_session(s)}" for s in coached)
    if report.violations:
        lines.append("Does not pass the rules:")
        lines.extend(f"  {when(f)}: {f.reason} ({f.check})" for f in report.violations)
    else:
        lines.append("Passes every rule.")
    if report.notices:
        lines.append("To know:")
        lines.extend(f"  {when(f)}: {f.reason} ({f.check})" for f in report.notices)
    return "\n".join(lines)


def _commitment(commitment: PlannedCommitment) -> str:
    """Describe one fixed commitment on a line.

    Args:
        commitment: The commitment.

    Returns:
        Its name, kind, time and duration.
    """
    start = "time unknown" if commitment.start is None else f"{commitment.start:%H:%M}"
    duration = "" if commitment.duration_minutes is None else f", {commitment.duration_minutes} min"
    return f"{commitment.name} (fixed {commitment.kind}, {start}{duration})"


def _session(session: PlannedSession) -> str:
    """Describe one coached session on a line.

    Args:
        session: The session.

    Returns:
        Its title, slot, sport, zone, duration, distance and description.
    """
    marks = [str(session.slot), str(session.sport), f"zone {session.zone}"]
    marks.append(f"{session.duration_minutes} min")
    if session.distance_km is not None:
        marks.append(f"{session.distance_km:.1f} km")
    key = "key, " if session.is_key else ""
    return f"{session.title} ({key}{', '.join(marks)}): {session.description}"


if __name__ == "__main__":
    sys.exit(main())
