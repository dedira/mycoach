"""Command `mycoach-plan`: show the planned week and whether it passes the rules.

The latest stored version of the week is shown day by day, then the result of every
guardrail. A week without a stored plan says so.
"""

import argparse
import datetime as dt
import sys
from enum import StrEnum

from mycoach.activities import SportFamily
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory, rules_directory
from mycoach.cli.training import constraints_path, recorded_activities
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import MyCoachError
from mycoach.guardrails import EarlierRun, Violation, check_week
from mycoach.load import METRES_PER_KILOMETRE
from mycoach.plan_store import LocalPlanStore, StoredPlan
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RunningSessionSpike
from mycoach.week_plan import PlannedSession, week_start_of


class Week(StrEnum):
    """Which week to show."""

    CURRENT = "current"
    NEXT = "next"


def main(argv: list[str] | None = None) -> int:
    """Show the latest plan of a week and its guardrail results.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-plan", description="Show the planned week and whether it passes the rules."
    )
    parser.add_argument("--week", choices=list(Week), default=Week.CURRENT, help="week to show")
    arguments = parser.parse_args(argv)
    today = dt.datetime.now().astimezone().date()
    week_start = week_start_of(today)
    if Week(arguments.week) is Week.NEXT:
        week_start += dt.timedelta(days=DAYS_IN_WEEK)
    try:
        stored = LocalPlanStore(data_directory()).latest(week_start)
        if stored is None:
            print(f"No plan for the week of {week_start:%A %Y-%m-%d} yet.")
            return EXIT_OK
        violations = _check(stored)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(_text(stored, violations))
    return EXIT_OK


def _check(stored: StoredPlan) -> list[Violation]:
    """Check a stored plan against today's constraints, rules and recorded runs.

    Args:
        stored: The plan.

    Returns:
        Its violations.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    rules_dir = rules_directory()
    spike = RunningSessionSpike.load(rules_dir)
    since = stored.plan.week_start - dt.timedelta(days=spike.lookback_days)
    earlier = [
        EarlierRun(day=a.start_local.date(), distance_km=a.distance_m / METRES_PER_KILOMETRE)
        for a in recorded_activities()
        if a.sport_family is SportFamily.RUNNING
        and a.distance_m
        and since <= a.start_local.date() < stored.plan.week_start
    ]
    return check_week(
        stored.plan,
        AthleteConstraints.load(constraints_path()),
        PlanningRules.load(rules_dir),
        spike,
        earlier,
    )


def _text(stored: StoredPlan, violations: list[Violation]) -> str:
    """Write the plan and its checks for a person.

    Args:
        stored: The plan.
        violations: Its violations.

    Returns:
        The week day by day, its rationale, then the checks.
    """
    plan = stored.plan
    lines = [
        f"Week of {plan.week_start:%A %Y-%m-%d}, version {stored.version} by {stored.author}",
        plan.rationale,
    ]
    for day in plan.days():
        sessions = [s for s in plan.sessions if s.day == day]
        lines.append(f"{day:%A %Y-%m-%d}: {'rest' if not sessions else ''}".rstrip())
        lines.extend(f"  {_session(s)}" for s in sessions)
    if violations:
        lines.append("Does not pass the rules:")
        lines.extend(f"  {v.day:%A}: {v.reason} ({v.check})" for v in violations)
    else:
        lines.append("Passes every rule.")
    return "\n".join(lines)


def _session(session: PlannedSession) -> str:
    """Describe one planned session on a line.

    Args:
        session: The session.

    Returns:
        Its title, sport, zone, duration, distance and description.
    """
    marks = [f"zone {session.zone}", f"{session.duration_minutes} min"]
    if session.distance_km is not None:
        marks.append(f"{session.distance_km:.1f} km")
    tags = "key, " if session.is_key else ""
    tags += f"{session.commitment}, " if session.commitment is not None else ""
    return f"{session.title} ({tags}{session.sport}, {', '.join(marks)}): {session.description}"


if __name__ == "__main__":
    sys.exit(main())
