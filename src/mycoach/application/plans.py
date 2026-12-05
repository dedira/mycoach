"""Week operations: show a planned week with its checks, or propose next week.

A proposal asks the reasoning model for the coached sessions around the fixed
commitments, checks every one with the guardrails, and stores only a week that passes.
"""

import datetime as dt
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from mycoach.application.model import model_gateway
from mycoach.application.settings import (
    data_directory,
    health_path,
    heart_rate_path,
    interaction_path,
    knowledge_directory,
    races_path,
    rules_directory,
    sports_path,
    write_lock,
)
from mycoach.application.training import training_references
from mycoach.application.week_inputs import (
    ChangedInput,
    CheckedPlan,
    Week,
    WeekInputs,
    store_if_still_passing,
    week_start,
)
from mycoach.athlete_health import AthleteHealth
from mycoach.athlete_interaction import AthleteInteraction
from mycoach.athlete_sports import AthleteSports
from mycoach.guardrail_report import GuardrailReport
from mycoach.heart_rate import HeartRateProfile
from mycoach.knowledge import planning_knowledge
from mycoach.plan_store import LocalPlanStore
from mycoach.planning import Proposal, build_context, propose_week
from mycoach.planning_rules import ZoneBand, ZoneEffortBands
from mycoach.races import TargetRaces
from mycoach.week_plan import commitments_on, week_days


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
    report = WeekInputs(week).check(stored.plan)
    checked = CheckedPlan(stored=stored, report=report)
    return PlannedWeek(week_start=monday, checked=checked, zone_bands=zone_bands)


def propose_next_week() -> WeekProposal:
    """Ask the coach for next week, and store it if it passes the guardrails.

    The model works for minutes on the inputs read when it starts. If the athlete changes
    one meanwhile, the week is checked again against the inputs as they are when it ends,
    under the write lock, and stored only if it still passes; the model is not asked
    again. The current week is planned again by `application.replanning`.

    Returns:
        The proposals, the plan stored, and the inputs that changed meanwhile.

    Raises:
        WeekStartedError: The week proposed started before the proposal ended.
        MyCoachError: A file, a rule, a card or the model cannot be read or called.
    """
    inputs = WeekInputs(Week.NEXT)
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
        HeartRateProfile.load(heart_rate_path()),
        inputs.rules,
        inputs.spike,
        inputs.history,
        planning_knowledge(knowledge_directory()),
        AthleteSports.load(sports_path()),
        AthleteHealth.load(health_path()),
        AthleteInteraction.load(interaction_path()),
    )
    proposal = propose_week(context, commitments, model_gateway(), inputs.check)
    if proposal.plan is None:
        return WeekProposal(proposal=proposal, checked=None, changed_inputs=(), refused=None)
    moved = (
        f"the week of {inputs.week_start:%A %Y-%m-%d} started while it was proposed: "
        "ask again for next week"
    )
    outcome = store_if_still_passing(inputs, proposal.plan, proposal.report, moved)
    return WeekProposal(
        proposal=proposal,
        checked=outcome.checked,
        changed_inputs=outcome.changed_inputs,
        refused=outcome.refused,
    )
