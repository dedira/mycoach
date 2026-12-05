"""What the guardrails and the planner read of a week, and how a new version is stored.

A new version of a week is asked from the reasoning model on the inputs read when it
starts, and takes minutes. If the athlete changes an input meanwhile, the version is
checked again against the inputs as they are when it ends, under the write lock, and
stored only if it still passes; the model is not asked again.
"""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import (
    constraints_path,
    data_directory,
    health_path,
    rules_directory,
    sports_path,
    write_lock,
)
from mycoach.application.training import current_summary, recorded_activities
from mycoach.athlete_health import AthleteHealth
from mycoach.athlete_sports import AthleteSports
from mycoach.conservative_mode import painful_areas
from mycoach.constraints import AthleteConstraints
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import PlanRestoredError, WeekStartedError
from mycoach.facts import UnavailabilityFact
from mycoach.guardrail_report import GuardrailReport, History
from mycoach.guardrails import check_week
from mycoach.journal import LocalJournal
from mycoach.load import LoadSummary
from mycoach.plan_store import LocalPlanStore, PlanAuthor, StoredPlan
from mycoach.planning_history import first_day_to_plan, history_before
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.sport_guardrails import not_practised
from mycoach.week_plan import WeekPlan, commitments_on, week_days, week_start_of


class Week(StrEnum):
    """Which week to act on."""

    CURRENT = "current"
    NEXT = "next"


class ChangedInput(StrEnum):
    """An input of the week that changed while a version of it was asked for."""

    MEMORY = "memory"
    FACTS = "facts"
    ACTIVITIES = "activities"
    PLAN = "plan"
    SPORTS = "sports"
    HEALTH = "health"


class CheckedPlan(BaseModel):
    """A stored plan and what the guardrails say of it.

    Attributes:
        stored: The plan, with its version and author.
        report: Its guardrail report.
    """

    model_config = ConfigDict(frozen=True)

    stored: StoredPlan
    report: GuardrailReport


class StoreOutcome(BaseModel):
    """What became of a version checked again before it was stored.

    Attributes:
        checked: The plan stored and its report, None when it was refused.
        changed_inputs: The inputs that changed while it was asked for.
        refused: What it breaks against the inputs as they are now, None when stored.
    """

    model_config = ConfigDict(frozen=True)

    checked: CheckedPlan | None
    changed_inputs: tuple[ChangedInput, ...]
    refused: GuardrailReport | None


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


class WeekInputs:
    """What the guardrails and the planner read, gathered once.

    Attributes:
        week: Which week.
        today: The athlete's current date.
        week_start: Monday of the week acted on.
        plans_from: First day a new version of the week decides; the days before are
            past, and so is today once a session is done.
        constraints: The athlete's constraints.
        sports: The sports the athlete said, None when not saved.
        health: The body areas at risk the athlete said, None when not saved.
        rules: The planning rules.
        spike: The run spike rule.
        summary: The load up to today.
        facts: Every fact recorded from the athlete's messages.
        activities: Every recorded activity.
        history: What comes before the days planned, and the days said unavailable.
        this_week_version: Version of the current week's plan the history read, None
            when it has none.
        latest_version: Version of the plan of the week acted on, None when it has none.
        latest_author: Who made that version, None when the week has no plan.
    """

    def __init__(self, week: Week) -> None:
        """Read every input of the week.

        Args:
            week: Which week.

        Raises:
            MyCoachError: A file, a rule or an activity cannot be read.
        """
        self.week = week
        self.today = dt.datetime.now().astimezone().date()
        self.week_start = week_start(week, self.today)
        rules_dir = rules_directory()
        self.constraints = AthleteConstraints.load(constraints_path())
        self.sports = AthleteSports.load(sports_path())
        self.health = AthleteHealth.load(health_path())
        self.rules = PlanningRules.load(rules_dir)
        self.spike = RunningSessionSpike.load(rules_dir)
        self.summary: LoadSummary = current_summary()
        self.plans_from = first_day_to_plan(self.week_start, self.today, self.summary.sessions)
        store = LocalPlanStore(data_directory(), write_lock())
        this_week = store.latest(week_start_of(self.today))
        self.this_week_version = None if this_week is None else this_week.version
        acted_on = store.latest(self.week_start)
        self.latest_version = None if acted_on is None else acted_on.version
        self.latest_author = None if acted_on is None else acted_on.author
        self.facts = LocalJournal(data_directory(), write_lock()).facts()
        self.activities = recorded_activities()
        unavailable = [
            f.day
            for f in self.facts
            if isinstance(f, UnavailabilityFact) and f.day in week_days(self.week_start)
        ]
        self.history: History = history_before(
            self.week_start,
            self.plans_from,
            self.today,
            self.summary.sessions,
            self.activities,
            None if this_week is None else this_week.plan,
            self.rules,
            RpeCategoryAnchors.load(rules_dir),
            self.spike,
            unavailable,
            commitments_on(
                self.constraints,
                [d for d in week_days(week_start_of(self.today)) if d >= self.today],
            ),
        )

    def changes_since(self, earlier: WeekInputs) -> tuple[ChangedInput, ...]:
        """Say which inputs the athlete changed since earlier ones were read.

        Only what the guardrails read is compared: races, training references and the
        heart rate profile only feed the model, or the load. The current week's plan is
        compared too, since a replanning of it may end while next week is proposed.

        Args:
            earlier: The inputs read before.

        Returns:
            The inputs that differ, in the order of `ChangedInput`.
        """
        is_changed = {
            ChangedInput.MEMORY: self.constraints != earlier.constraints,
            ChangedInput.FACTS: self.facts != earlier.facts,
            ChangedInput.ACTIVITIES: self.activities != earlier.activities,
            ChangedInput.PLAN: self.this_week_version != earlier.this_week_version,
            ChangedInput.SPORTS: self.sports != earlier.sports,
            ChangedInput.HEALTH: self.health != earlier.health,
        }
        return tuple(kind for kind in ChangedInput if is_changed[kind])

    def check(self, plan: WeekPlan) -> GuardrailReport:
        """Check a plan of the week with the guardrails.

        Args:
            plan: The plan.

        Returns:
            The report.
        """
        return check_week(
            plan,
            self.constraints,
            self.rules,
            self.spike,
            self.history,
            not_practised(self.sports),
            painful_areas(self.health),
        )


def store_if_still_passing(
    inputs: WeekInputs, plan: WeekPlan, report: GuardrailReport, moved: str
) -> StoreOutcome:
    """Check a new version again against the inputs as they are now, and store it if it passes.

    Args:
        inputs: The inputs the version was asked on.
        plan: The version, which passed the guardrails on those inputs.
        report: Its report on those inputs.
        moved: What the athlete is told when the first day to plan moved meanwhile.

    Returns:
        The plan stored, or the report that refuses it, and the inputs that changed.

    Raises:
        WeekStartedError: The first day to plan moved while the version was asked for.
        PlanRestoredError: The athlete restored a version of the week meanwhile.
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    lock = write_lock()
    with lock.held():
        current = WeekInputs(inputs.week)
        if current.plans_from != inputs.plans_from:
            raise WeekStartedError(moved)
        is_restored_meanwhile = (
            current.latest_version != inputs.latest_version
            and current.latest_author is PlanAuthor.ATHLETE
        )
        if is_restored_meanwhile:
            raise PlanRestoredError(
                "you restored a version of this week meanwhile: the coach's new one is not "
                "stored, ask again to replan it"
            )
        changed = current.changes_since(inputs)
        checked_report = current.check(plan) if changed else report
        if not checked_report.passes:
            return StoreOutcome(checked=None, changed_inputs=changed, refused=checked_report)
        stored = LocalPlanStore(data_directory(), lock).add(
            plan, PlanAuthor.COACH, dt.datetime.now().astimezone()
        )
    return StoreOutcome(
        checked=CheckedPlan(stored=stored, report=checked_report),
        changed_inputs=changed,
        refused=None,
    )
