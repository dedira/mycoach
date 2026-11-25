"""Command `mycoach-plan`: show the planned week and whether it passes the rules.

The latest stored version of the week is shown day by day, then the result of every
guardrail. The guardrails look back before the week: sessions done up to today, with
their effort, and for next week the sessions planned for the rest of this one.
"""

import argparse
import datetime as dt
import sys
from enum import StrEnum

from mycoach.activities import Activity, SportFamily
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory, rules_directory
from mycoach.cli.training import constraints_path, current_summary, recorded_activities
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import MyCoachError
from mycoach.guardrails import (
    GuardrailReport,
    History,
    check_week,
    commitment_is_hard,
    session_is_hard,
)
from mycoach.load import FACT_SPORT_FAMILIES, METRES_PER_KILOMETRE, LoadSummary
from mycoach.plan_store import LocalPlanStore, StoredPlan
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.run_spikes import DatedRun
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
    history = _history(
        plan.week_start,
        today,
        current_summary(),
        recorded_activities(),
        store.latest(week_start_of(today)),
        rules,
        RpeCategoryAnchors.load(rules_dir),
        spike,
    )
    constraints = AthleteConstraints.load(constraints_path())
    return check_week(plan, constraints, rules, spike, history)


def _history(
    week_start: dt.date,
    today: dt.date,
    summary: LoadSummary,
    activities: list[Activity],
    this_week: StoredPlan | None,
    rules: PlanningRules,
    anchors: RpeCategoryAnchors,
    spike: RunningSessionSpike,
) -> History:
    """Gather the hard sessions and runs before a week: done up to today, planned after.

    Args:
        week_start: Monday of the planned week.
        today: The athlete's current date.
        summary: The load up to today, for the efforts of recent sessions.
        activities: Recorded activities, for the runs of the spike look-back.
        this_week: The plan of the current week, for its days after today.
        rules: The planning rules.
        anchors: The effort bands, to read a recorded effort.
        spike: The run spike rule, for its look-back window.

    Returns:
        The history.
    """
    hard_from = week_start - dt.timedelta(days=rules.hard_cap.window_days - 1)
    runs_from = week_start - dt.timedelta(days=spike.lookback_days)
    done = [s for s in summary.sessions if s.day < week_start]
    bands = [(s, anchors.band_of(s.effort) if s.effort is not None else None) for s in done]
    hard_days = [
        s.day
        for s, band in bands
        if s.day >= hard_from and band is not None and at_least(band, rules.hard_cap.hard_from_band)
    ]
    unrated = sum(1 for s, band in bands if s.day >= hard_from and band is None)
    runs = [
        DatedRun(
            day=a.start_local.date(),
            distance_km=a.distance_m / METRES_PER_KILOMETRE,
            label=a.source_id,
        )
        for a in activities
        if a.sport_family is SportFamily.RUNNING
        and a.distance_m
        and runs_from <= a.start_local.date() < week_start
    ]
    planned: list[PlannedCommitment | PlannedSession] = []
    if this_week is not None and this_week.plan.week_start < week_start:
        plan = this_week.plan
        planned.extend(c for c in plan.commitments if today < c.day < week_start)
        planned.extend(s for s in plan.sessions if today < s.day < week_start)
    for item in planned:
        if isinstance(item, PlannedCommitment):
            if commitment_is_hard(item, rules) and item.day >= hard_from:
                hard_days.append(item.day)
            continue
        if session_is_hard(item, rules) and item.day >= hard_from:
            hard_days.append(item.day)
        is_run = FACT_SPORT_FAMILIES[item.sport] is SportFamily.RUNNING
        if is_run and item.distance_km:
            runs.append(DatedRun(day=item.day, distance_km=item.distance_km, label=item.title))
    return History(hard_days=hard_days, unrated_sessions=unrated, runs=runs)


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
