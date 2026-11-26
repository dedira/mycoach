"""Command `mycoach-memory`: show what the coach remembers, accept or reject its proposals.

The memory is the athlete's constraints file. The coach proposes changes from the
athlete's messages; nothing is written before the athlete accepts, and every change is
kept with the file before and after it.
"""

import argparse
import datetime as dt
import sys
from enum import StrEnum

from mycoach.application.memory import (
    MemoryView,
    ProposalOutcome,
    accept_proposal,
    reject_proposal,
    show_memory,
)
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.clock import format_clock_time
from mycoach.days import WEEKDAY_ORDER
from mycoach.errors import MyCoachError
from mycoach.memory import NO_DAY

ACCEPT_HINT = "mise run memory -- accept"
"""How the athlete accepts a proposal, shown with each one."""

UNKNOWN = "unknown"
"""Shown for available minutes not given."""

NO_SLOT = "no slot"
"""Shown for a day without any slot."""


class Action(StrEnum):
    """What the command does."""

    SHOW = "show"
    ACCEPT = "accept"
    REJECT = "reject"


def main(argv: list[str] | None = None) -> int:
    """Show the memory, or accept or reject a proposal.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-memory", description="Show what the coach remembers, or decide on a proposal."
    )
    parser.add_argument("action", choices=list(Action), nargs="?", default=Action.SHOW)
    parser.add_argument("reference", nargs="?", help="proposal reference, for accept or reject")
    arguments = parser.parse_args(argv)
    action = Action(arguments.action)
    if action is not Action.SHOW and not arguments.reference:
        parser.error(f"{action} needs the reference of a proposal")
    now = dt.datetime.now().astimezone()
    try:
        if action is Action.SHOW:
            print(_show(show_memory(now.date())))
        elif action is Action.REJECT:
            print(f"Not remembered: {reject_proposal(arguments.reference, now).description}")
        else:
            print(f"Remembered: {accept_proposal(arguments.reference, now).description}")
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT_OK


def proposal_line(outcome: ProposalOutcome) -> str:
    """Say what happened to one change a message states.

    Args:
        outcome: The outcome.

    Returns:
        The change proposed with its reference, or not proposed with why.
    """
    if outcome.proposal is None:
        return f"Not proposed for memory, {outcome.description}: {outcome.not_proposed_because}"
    return (
        f"To remember, once you accept: {outcome.description} "
        f"({ACCEPT_HINT} {outcome.proposal.reference})"
    )


def _show(view: MemoryView) -> str:
    """Write what the coach remembers, what waits, and next week's fixed commitments.

    Args:
        view: The memory and what waits.

    Returns:
        The text.
    """
    constraints = view.constraints
    pending = view.pending
    lines = ["Weekly commitments:"]
    lines.extend(
        f"  {c.name} ({c.kind}, {c.sport}): {', '.join(d.value for d in c.weekdays)}"
        f"{'' if c.start is None else ' at ' + format_clock_time(c.start)}"
        for c in constraints.weekly_commitments
    )
    lines.append("Dated commitments to come:")
    lines.extend(
        f"  {c.name} ({c.kind}, {c.sport}): {c.date:%A %Y-%m-%d}"
        for c in view.upcoming_dated_commitments
    )
    lines.append("Availability:")
    for weekday in WEEKDAY_ORDER:
        day = constraints.availability.of(weekday)
        minutes = UNKNOWN if day.minutes is None else f"{day.minutes} min"
        slots = ", ".join(s.value for s in day.slots) or NO_SLOT
        lines.append(f"  {weekday.value}: {minutes}, {slots}")
    preferences = constraints.preferences
    long_run = ", ".join(d.value for d in preferences.long_run_weekdays) or NO_DAY
    rest = ", ".join(d.value for d in preferences.rest_weekdays) or NO_DAY
    lines.append(f"Preferences: long run on {long_run}; rest on {rest}")
    lines.append("Waiting for your decision:" if pending else "Nothing waits for your decision.")
    lines.extend(f"  {p.reference}: {p.description}" for p in pending)
    lines.append(f"Fixed commitments of the week of {view.next_week_start:%A %Y-%m-%d}:")
    lines.extend(
        f"  {c.day:%A}: {c.name}{'' if c.start is None else ' at ' + format_clock_time(c.start)}"
        for c in view.next_week_commitments
    )
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
