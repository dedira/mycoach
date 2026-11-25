"""Command `mycoach-plan`: show the planned week and whether it passes the rules.

The latest stored version of the week is shown day by day, then the result of every
guardrail, which also look at what comes before the week.
"""

import argparse
import datetime as dt
import sys
from enum import StrEnum

from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory, rules_directory
from mycoach.cli.training import constraints_path, current_summary, recorded_activities
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import MyCoachError
from mycoach.guardrails import GuardrailReport, check_week
from mycoach.plan_store import LocalPlanStore, StoredPlan
from mycoach.planning_history import history_before
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekPlan, week_start_of


class Week(StrEnum):
    """Which week to show."""

    CURRENT = "current"
    NEXT = "next"


def main(argv: list[str] | None = None) -> int:
    """Show the latest plan of a week and its guardrail results.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code: an error when the plan breaks a rule.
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
        store = LocalPlanStore(data_directory())
        stored = store.latest(week_start)
        if stored is None:
            print(f"No plan for the week of {week_start:%A %Y-%m-%d} yet.")
            return EXIT_OK
        report = _check(stored.plan, store, today)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    print(_text(stored, report))
    return EXIT_OK if report.passes else EXIT_ERROR


def _check(plan: WeekPlan, store: LocalPlanStore, today: dt.date) -> GuardrailReport:
    """Check a plan against the constraints, the rules and what comes before the week.

    Args:
        plan: The plan.
        store: The stored plans, for the rest of the current week.
        today: The athlete's current date.

    Returns:
        The guardrail report.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    rules_dir = rules_directory()
    rules = PlanningRules.load(rules_dir)
    spike = RunningSessionSpike.load(rules_dir)
    this_week = store.latest(week_start_of(today))
    history = history_before(
        plan.week_start,
        today,
        current_summary().sessions,
        recorded_activities(),
        None if this_week is None else this_week.plan,
        rules,
        RpeCategoryAnchors.load(rules_dir),
        spike,
    )
    constraints = AthleteConstraints.load(constraints_path())
    return check_week(plan, constraints, rules, spike, history)


def _text(stored: StoredPlan, report: GuardrailReport) -> str:
    """Write the plan and its checks for a person.

    Args:
        stored: The plan.
        report: Its guardrail report.

    Returns:
        The week day by day, its rationale, then the checks.
    """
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
        lines.extend(f"  {f.day:%A}: {f.reason} ({f.check})" for f in report.violations)
    else:
        lines.append("Passes every rule.")
    if report.notices:
        lines.append("To know:")
        lines.extend(f"  {f.day:%A}: {f.reason} ({f.check})" for f in report.notices)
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
