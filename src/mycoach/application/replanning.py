"""Plan the rest of the current week again, and store the new version at once.

The new version keeps the days already past, counts what was done in them, and becomes
the plan as soon as it passes the guardrails, with the days whose sessions changed; the
earlier versions stay stored.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from mycoach.application.model import model_gateway
from mycoach.application.settings import (
    data_directory,
    health_path,
    heart_rate_path,
    interaction_path,
    knowledge_directory,
    races_path,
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
)
from mycoach.athlete_health import AthleteHealth
from mycoach.athlete_interaction import AthleteInteraction
from mycoach.athlete_sports import AthleteSports
from mycoach.errors import WeekOverError
from mycoach.guardrail_report import GuardrailReport
from mycoach.heart_rate import HeartRateProfile
from mycoach.knowledge import planning_knowledge
from mycoach.plan_store import LocalPlanStore
from mycoach.planning import Proposal, build_context
from mycoach.races import TargetRaces
from mycoach.replanning import build_replanning_context, changed_days, replan_week
from mycoach.week_plan import commitments_on, week_days


class WeekReplan(BaseModel):
    """The outcome of planning the rest of the current week again.

    Attributes:
        plans_from: First day planned again; the days before stay as they were.
        proposal: Every proposal and what the guardrails said of it, against the inputs
            read when it started.
        checked: The new version stored and its report, None when nothing was stored.
        changed_days: Days whose sessions differ from the previous version, empty when
            nothing was stored.
        changed_inputs: The inputs that changed while the week was planned again.
        refused: What the new version breaks against the inputs as they are now, when
            they changed and it no longer passes; nothing is stored then.
    """

    model_config = ConfigDict(frozen=True)

    plans_from: dt.date
    proposal: Proposal
    checked: CheckedPlan | None
    changed_days: list[dt.date]
    changed_inputs: tuple[ChangedInput, ...]
    refused: GuardrailReport | None


def replan_this_week() -> WeekReplan:
    """Ask the coach for the rest of this week, and make it the plan if it passes.

    Returns:
        The proposals, the version stored, the days it changed and the inputs that
        changed meanwhile.

    Raises:
        WeekOverError: Today is the week's last day and a session is done on it.
        WeekStartedError: The first day to plan moved before the new version ended.
        MyCoachError: A file, a rule, a card or the model cannot be read or called.
    """
    inputs = WeekInputs(Week.CURRENT)
    days = week_days(inputs.week_start)
    if inputs.plans_from > days[-1]:
        raise WeekOverError("no day of this week is left to plan: plan next week instead")
    stored = LocalPlanStore(data_directory(), write_lock()).latest(inputs.week_start)
    previous = None if stored is None else stored.plan
    all_commitments = commitments_on(inputs.constraints, days)
    context = build_context(
        inputs.week_start,
        inputs.constraints,
        all_commitments,
        inputs.history.unavailable_days,
        TargetRaces.load(races_path()).upcoming(inputs.today),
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
    replanning = build_replanning_context(
        context, inputs.plans_from, inputs.history.week_so_far, inputs.facts, previous
    )
    proposal = replan_week(
        replanning, inputs.plans_from, previous, all_commitments, model_gateway(), inputs.check
    )
    if proposal.plan is None:
        return WeekReplan(
            plans_from=inputs.plans_from,
            proposal=proposal,
            checked=None,
            changed_days=[],
            changed_inputs=(),
            refused=None,
        )
    moved = "the days left to plan this week moved meanwhile: ask again to replan it"
    outcome = store_if_still_passing(inputs, proposal.plan, proposal.report, moved)
    changed = (
        [] if outcome.checked is None else changed_days(previous, proposal.plan, inputs.plans_from)
    )
    return WeekReplan(
        plans_from=inputs.plans_from,
        proposal=proposal,
        checked=outcome.checked,
        changed_days=changed,
        changed_inputs=outcome.changed_inputs,
        refused=outcome.refused,
    )
