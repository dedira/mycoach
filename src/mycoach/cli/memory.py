"""Command `mycoach-memory`: show what the coach remembers, accept or reject its proposals.

The memory is the athlete's constraints file. The coach proposes changes from the
athlete's messages; nothing is written before the athlete accepts, and every change is
kept with the file before and after it.
"""

import argparse
import datetime as dt
import sys
import uuid
from collections.abc import Sequence
from enum import StrEnum

from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory
from mycoach.cli.training import constraints_path
from mycoach.clock import format_clock_time
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK, WEEKDAY_ORDER
from mycoach.errors import MemoryConflictError, MyCoachError
from mycoach.memory import (
    NO_DAY,
    DatedCommitmentUpdate,
    MemoryUpdate,
    apply_update,
    describe_update,
)
from mycoach.memory_store import Decision, LocalMemoryStore, MemoryProposal
from mycoach.week_plan import commitments_on, week_days, week_start_of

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
    store = LocalMemoryStore(data_directory())
    try:
        if action is Action.SHOW:
            print(_show(AthleteConstraints.load(constraints_path()), store.pending(), now.date()))
            return EXIT_OK
        proposal = store.find(arguments.reference)
        if action is Action.REJECT:
            store.decide(proposal, Decision.REJECTED, now)
            print(f"Not remembered: {proposal.description}")
            return EXIT_OK
        _accept(store, proposal, now)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(f"Remembered: {proposal.description}")
    return EXIT_OK


def _accept(store: LocalMemoryStore, proposal: MemoryProposal, now: dt.datetime) -> None:
    """Apply an accepted proposal to the current constraints and write them.

    Args:
        store: The memory store.
        proposal: The proposal.
        now: The current time, with the time zone.

    Raises:
        MemoryConflictError: The proposal no longer fits the current constraints.
        ConfigurationError: A file cannot be read or written.
    """
    path = constraints_path()
    before = AthleteConstraints.load(path)
    after = apply_update(before, proposal.update)
    store.write_constraints(path, proposal, before, after, now)
    store.decide(proposal, Decision.ACCEPTED, now)


def propose_changes(
    updates: Sequence[MemoryUpdate], message_id: str, now: dt.datetime
) -> list[str]:
    """Turn the changes a message states into proposals, and say what happened to each.

    Args:
        updates: The changes.
        message_id: The message they come from.
        now: The current time, with the time zone.

    Returns:
        One line per change: proposed with its reference, or not proposed with why.

    Raises:
        ConfigurationError: The constraints or the memory files cannot be read or written.
    """
    if not updates:
        return []
    constraints = AthleteConstraints.load(constraints_path())
    store = LocalMemoryStore(data_directory())
    lines: list[str] = []
    for update in updates:
        description = describe_update(update, constraints)
        is_past = isinstance(update, DatedCommitmentUpdate) and update.date < now.date()
        if is_past:
            lines.append(f"Not proposed for memory, {description}: this date has passed")
            continue
        try:
            apply_update(constraints, update)
        except MemoryConflictError as error:
            lines.append(f"Not proposed for memory, {description}: {error}")
            continue
        proposal = MemoryProposal(
            proposal_id=str(uuid.uuid4()),
            message_id=message_id,
            proposed_at=now,
            update=update,
            description=description,
        )
        store.propose(proposal)
        lines.append(
            f"To remember, once you accept: {description} ({ACCEPT_HINT} {proposal.reference})"
        )
    return lines


def _show(
    constraints: AthleteConstraints, pending: Sequence[MemoryProposal], today: dt.date
) -> str:
    """Write what the coach remembers, what waits, and next week's fixed commitments.

    Args:
        constraints: The memory.
        pending: Proposals waiting for a decision.
        today: The athlete's current date.

    Returns:
        The text.
    """
    lines = ["Weekly commitments:"]
    lines.extend(
        f"  {c.name} ({c.kind}, {c.sport}): {', '.join(d.value for d in c.weekdays)}"
        f"{'' if c.start is None else ' at ' + format_clock_time(c.start)}"
        for c in constraints.weekly_commitments
    )
    upcoming = [c for c in constraints.dated_commitments if c.date >= today]
    lines.append("Dated commitments to come:")
    lines.extend(f"  {c.name} ({c.kind}, {c.sport}): {c.date:%A %Y-%m-%d}" for c in upcoming)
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
    next_monday = week_start_of(today) + dt.timedelta(days=DAYS_IN_WEEK)
    lines.append(f"Fixed commitments of the week of {next_monday:%A %Y-%m-%d}:")
    lines.extend(
        f"  {c.day:%A}: {c.name}{'' if c.start is None else ' at ' + format_clock_time(c.start)}"
        for c in commitments_on(constraints, week_days(next_monday))
    )
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
