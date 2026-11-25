"""Command `mycoach-plan`: propose a week, or show the planned week and its checks.

`propose` asks the reasoning model for the coached sessions around the fixed
commitments, checks every proposal with the guardrails, and stores only a week that
passes; a rejected proposal is never shown. `show` prints the latest stored week, day
by day, with the result of every guardrail.
"""

import argparse
import datetime as dt
import sys
from enum import StrEnum

from mycoach.cli.model import model_gateway
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory, rules_directory
from mycoach.cli.training import (
    constraints_path,
    current_summary,
    knowledge_directory,
    races_path,
    recorded_activities,
    training_references,
)
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import MyCoachError
from mycoach.facts import UnavailabilityFact
from mycoach.guardrails import Finding, GuardrailReport, History, check_week
from mycoach.journal import LocalJournal
from mycoach.knowledge import planning_knowledge
from mycoach.load import LoadSummary
from mycoach.plan_store import LocalPlanStore, PlanAuthor, StoredPlan
from mycoach.planning import Proposal, build_context, propose_week
from mycoach.planning_history import history_before
from mycoach.planning_rules import PlanningRules
from mycoach.races import TargetRaces
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.week_plan import (
    PlannedCommitment,
    PlannedSession,
    WeekPlan,
    commitments_on,
    week_days,
    week_start_of,
)

WEEK_LABEL = "Week"
"""Shown instead of a weekday for a finding about the whole week."""


class Action(StrEnum):
    """What the command does."""

    SHOW = "show"
    PROPOSE = "propose"


class Week(StrEnum):
    """Which week to act on."""

    CURRENT = "current"
    NEXT = "next"


class Inputs:
    """What the guardrails and the planner read, gathered once.

    Attributes:
        today: The athlete's current date.
        week_start: Monday of the week acted on.
        constraints: The athlete's constraints.
        rules: The planning rules.
        spike: The run spike rule.
        summary: The load up to today.
        history: What comes before the week, and the days said unavailable.
    """

    def __init__(self, week: Week) -> None:
        """Read every input of the week.

        Args:
            week: Which week.

        Raises:
            MyCoachError: A file, a rule or an activity cannot be read.
        """
        self.today = dt.datetime.now().astimezone().date()
        self.week_start = week_start_of(self.today)
        if week is Week.NEXT:
            self.week_start += dt.timedelta(days=DAYS_IN_WEEK)
        rules_dir = rules_directory()
        self.constraints = AthleteConstraints.load(constraints_path())
        self.rules = PlanningRules.load(rules_dir)
        self.spike = RunningSessionSpike.load(rules_dir)
        self.summary: LoadSummary = current_summary()
        store = LocalPlanStore(data_directory())
        this_week = store.latest(week_start_of(self.today))
        facts = LocalJournal(data_directory()).facts()
        unavailable = [
            f.day
            for f in facts
            if isinstance(f, UnavailabilityFact) and f.day in week_days(self.week_start)
        ]
        self.history: History = history_before(
            self.week_start,
            self.today,
            self.summary.sessions,
            recorded_activities(),
            None if this_week is None else this_week.plan,
            self.rules,
            RpeCategoryAnchors.load(rules_dir),
            self.spike,
            unavailable,
        )

    def check(self, plan: WeekPlan) -> GuardrailReport:
        """Check a plan of the week with the guardrails.

        Args:
            plan: The plan.

        Returns:
            The report.
        """
        return check_week(plan, self.constraints, self.rules, self.spike, self.history)


def main(argv: list[str] | None = None) -> int:
    """Propose or show a week.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code: an error when the week shown breaks a rule, or when no
        proposal passed.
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
            return _propose(Inputs(week))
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
    today = dt.datetime.now().astimezone().date()
    week_start = week_start_of(today)
    if week is Week.NEXT:
        week_start += dt.timedelta(days=DAYS_IN_WEEK)
    stored = LocalPlanStore(data_directory()).latest(week_start)
    if stored is None:
        print(f"No plan for the week of {week_start:%A %Y-%m-%d} yet.")
        return EXIT_OK
    report = Inputs(week).check(stored.plan)
    print(_text(stored, report))
    return EXIT_OK if report.passes else EXIT_ERROR


def _propose(inputs: Inputs) -> int:
    """Ask the coach for a week, store it if it passes, and print it.

    Args:
        inputs: What the planner reads.

    Returns:
        Process exit code.

    Raises:
        MyCoachError: A file, a rule, a card or the model cannot be read or called.
    """
    commitments = commitments_on(inputs.constraints, week_days(inputs.week_start))
    races = TargetRaces.load(races_path()).upcoming(inputs.today)
    context = build_context(
        inputs.week_start,
        inputs.constraints,
        commitments,
        inputs.history.unavailable_days,
        races,
        inputs.summary.sessions,
        training_references(),
        inputs.rules,
        inputs.spike,
        inputs.history,
        planning_knowledge(knowledge_directory()),
    )
    proposal = propose_week(context, commitments, model_gateway(), inputs.check)
    print(_attempts(proposal))
    if proposal.plan is None:
        return EXIT_ERROR
    store = LocalPlanStore(data_directory())
    stored = store.add(proposal.plan, PlanAuthor.COACH, dt.datetime.now().astimezone())
    print(_text(stored, proposal.report))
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
        + "; ".join(f"{_when(v)} {v.check}" for v in attempt.violations)
        for number, attempt in enumerate(proposal.attempts, 1)
        if attempt.violations
    ]
    if proposal.plan is None:
        lines.append(f"No week passed the rules after {len(proposal.attempts)} proposals.")
    return "\n".join(lines)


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
        lines.extend(f"  {_when(f)}: {f.reason} ({f.check})" for f in report.violations)
    else:
        lines.append("Passes every rule.")
    if report.notices:
        lines.append("To know:")
        lines.extend(f"  {_when(f)}: {f.reason} ({f.check})" for f in report.notices)
    return "\n".join(lines)


def _when(finding: Finding) -> str:
    """Name the day of a finding for the athlete.

    Args:
        finding: A finding.

    Returns:
        Its weekday, or "Week" for a finding about the whole week.
    """
    return WEEK_LABEL if finding.day is None else f"{finding.day:%A}"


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
