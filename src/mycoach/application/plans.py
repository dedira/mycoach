"""Week operations: show a planned week with its checks, or propose next week.

A proposal asks the reasoning model for the coached sessions around the fixed
commitments, checks every one with the guardrails, and stores only a week that passes.
"""

import datetime as dt
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from mycoach.application.model import model_gateway
from mycoach.application.settings import (
    constraints_path,
    data_directory,
    knowledge_directory,
    races_path,
    rules_directory,
    write_lock,
)
from mycoach.application.training import (
    current_summary,
    recorded_activities,
    training_references,
)
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import WeekStartedError
from mycoach.facts import UnavailabilityFact
from mycoach.guardrail_report import GuardrailReport, History
from mycoach.guardrails import check_week
from mycoach.journal import LocalJournal
from mycoach.knowledge import planning_knowledge
from mycoach.load import LoadSummary
from mycoach.plan_store import LocalPlanStore, PlanAuthor, StoredPlan
from mycoach.planning import Proposal, build_context, propose_week
from mycoach.planning_history import history_before
from mycoach.planning_rules import PlanningRules, ZoneBand, ZoneEffortBands
from mycoach.races import TargetRaces
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.week_plan import WeekPlan, commitments_on, week_days, week_start_of


class Week(StrEnum):
    """Which week to act on."""

    CURRENT = "current"
    NEXT = "next"


class ChangedInput(StrEnum):
    """An input of the week that changed while the week was proposed."""

    MEMORY = "memory"
    FACTS = "facts"
    ACTIVITIES = "activities"


class CheckedPlan(BaseModel):
    """A stored plan and what the guardrails say of it.

    Attributes:
        stored: The plan, with its version and author.
        report: Its guardrail report.
    """

    model_config = ConfigDict(frozen=True)

    stored: StoredPlan
    report: GuardrailReport


class PlannedWeek(BaseModel):
    """The latest plan of a week and its checks.

    Attributes:
        week_start: Monday of the week.
        checked: The latest plan and its report, None when the week has none.
        zone_bands: The effort band of each zone, so a client shows the effort of a
            planned session as the coach counts it.
    """

    model_config = ConfigDict(frozen=True)

    week_start: dt.date
    checked: CheckedPlan | None
    zone_bands: list[ZoneBand]


class WeekProposal(BaseModel):
    """The outcome of proposing next week.

    Attributes:
        proposal: Every proposal and what the guardrails said of it, against the inputs
            read when it started.
        checked: The plan stored and its report, None when nothing was stored.
        changed_inputs: The inputs that changed while the week was proposed; the week
            was then checked again against them before it was stored.
        refused: What the week breaks against the inputs as they are now, when they
            changed and the week no longer passes; nothing is stored then.
    """

    model_config = ConfigDict(frozen=True)

    proposal: Proposal
    checked: CheckedPlan | None
    changed_inputs: tuple[ChangedInput, ...]
    refused: GuardrailReport | None

    @model_validator(mode="after")
    def _refused_only_after_a_change(self) -> Self:
        """Check that a week is refused only after a change, and never also stored.

        Returns:
            The outcome.

        Raises:
            ValueError: It is refused without a change, or refused and stored.
        """
        is_refused = self.refused is not None
        if is_refused and (self.checked is not None or not self.changed_inputs):
            raise ValueError("a week is refused only after a change, and then not stored")
        return self


class _Inputs:
    """What the guardrails and the planner read, gathered once.

    Attributes:
        today: The athlete's current date.
        week_start: Monday of the week acted on.
        constraints: The athlete's constraints.
        rules: The planning rules.
        spike: The run spike rule.
        summary: The load up to today.
        facts: Every fact recorded from the athlete's messages.
        activities: Every recorded activity.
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
        self.week_start = week_start(week, self.today)
        rules_dir = rules_directory()
        self.constraints = AthleteConstraints.load(constraints_path())
        self.rules = PlanningRules.load(rules_dir)
        self.spike = RunningSessionSpike.load(rules_dir)
        self.summary: LoadSummary = current_summary()
        store = LocalPlanStore(data_directory(), write_lock())
        this_week = store.latest(week_start_of(self.today))
        self.facts = LocalJournal(data_directory(), write_lock()).facts()
        self.activities = recorded_activities()
        unavailable = [
            f.day
            for f in self.facts
            if isinstance(f, UnavailabilityFact) and f.day in week_days(self.week_start)
        ]
        self.history: History = history_before(
            self.week_start,
            self.today,
            self.summary.sessions,
            self.activities,
            None if this_week is None else this_week.plan,
            self.rules,
            RpeCategoryAnchors.load(rules_dir),
            self.spike,
            unavailable,
        )

    def changes_since(self, earlier: _Inputs) -> tuple[ChangedInput, ...]:
        """Say which inputs the athlete changed since earlier ones were read.

        Only what the guardrails read is compared: races, training references and the
        heart rate profile only feed the model, or the load, and the coach's plans of
        the week are only written by this proposal.

        Args:
            earlier: The inputs read before.

        Returns:
            The inputs that differ, in the order of `ChangedInput`.
        """
        is_changed = {
            ChangedInput.MEMORY: self.constraints != earlier.constraints,
            ChangedInput.FACTS: self.facts != earlier.facts,
            ChangedInput.ACTIVITIES: self.activities != earlier.activities,
        }
        return tuple(kind for kind in ChangedInput if is_changed[kind])

    def check(self, plan: WeekPlan) -> GuardrailReport:
        """Check a plan of the week with the guardrails.

        Args:
            plan: The plan.

        Returns:
            The report.
        """
        return check_week(plan, self.constraints, self.rules, self.spike, self.history)


def week_start(week: Week, today: dt.date) -> dt.date:
    """Find the Monday of a week.

    Args:
        week: Which week.
        today: The athlete's current date.

    Returns:
        The Monday.
    """
    monday = week_start_of(today)
    if week is Week.NEXT:
        monday += dt.timedelta(days=DAYS_IN_WEEK)
    return monday


def planned_week(week: Week) -> PlannedWeek:
    """Read the latest plan of a week and check it.

    Args:
        week: Which week.

    Returns:
        The plan and its report, or neither when the week has no plan.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    monday = week_start(week, dt.datetime.now().astimezone().date())
    zone_bands = ZoneEffortBands.load(rules_directory()).by_zone()
    stored = LocalPlanStore(data_directory(), write_lock()).latest(monday)
    if stored is None:
        return PlannedWeek(week_start=monday, checked=None, zone_bands=zone_bands)
    report = _Inputs(week).check(stored.plan)
    checked = CheckedPlan(stored=stored, report=report)
    return PlannedWeek(week_start=monday, checked=checked, zone_bands=zone_bands)


def propose_next_week() -> WeekProposal:
    """Ask the coach for next week, and store it if it passes the guardrails.

    Only next week can be proposed: what is already done this week would not count. The
    model works for minutes on the inputs read when it starts. If the athlete changes
    one meanwhile, the week is checked again against the inputs as they are when it ends,
    under the write lock, and stored only if it still passes; the model is not asked
    again.

    Returns:
        The proposals, the plan stored, and the inputs that changed meanwhile.

    Raises:
        WeekStartedError: The week proposed started before the proposal ended.
        MyCoachError: A file, a rule, a card or the model cannot be read or called.
    """
    inputs = _Inputs(Week.NEXT)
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
    if proposal.plan is None:
        return WeekProposal(proposal=proposal, checked=None, changed_inputs=(), refused=None)
    lock = write_lock()
    with lock.held():
        current = _Inputs(Week.NEXT)
        if current.week_start != inputs.week_start:
            raise WeekStartedError(
                f"the week of {inputs.week_start:%A %Y-%m-%d} started while it was proposed: "
                "ask again for next week"
            )
        changed = current.changes_since(inputs)
        report = current.check(proposal.plan) if changed else proposal.report
        if not report.passes:
            return WeekProposal(
                proposal=proposal, checked=None, changed_inputs=changed, refused=report
            )
        stored = LocalPlanStore(data_directory(), lock).add(
            proposal.plan, PlanAuthor.COACH, dt.datetime.now().astimezone()
        )
    return WeekProposal(
        proposal=proposal,
        checked=CheckedPlan(stored=stored, report=report),
        changed_inputs=changed,
        refused=None,
    )
