"""Unit tests for planning the rest of the current week again, with a scripted model."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mycoach.constraints import AthleteConstraints
from mycoach.days import Slot, Weekday
from mycoach.facts import Fact, Intensity, SessionFact, SessionStatus, SkippedSessionFact, Sport
from mycoach.guardrail_report import Check, History, WeekSoFar
from mycoach.guardrails import check_week
from mycoach.model_gateway import ModelGateway
from mycoach.planning import Proposal, build_context
from mycoach.planning_context import PlanningContext
from mycoach.planning_rules import PlanningRules
from mycoach.privacy import PersonalIdentifiers
from mycoach.replanning import (
    REPLANNING_INSTRUCTIONS,
    ReplanningContext,
    build_replanning_context,
    changed_days,
    replan_week,
    restored,
)
from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun
from mycoach.usage_log import LocalUsageLog
from mycoach.week_plan import WeekGoal, WeekPlan, commitments_on, week_days
from mycoach.write_lock import WriteLock
from tests.fixtures.extraction import SYNTHETIC_IDENTIFIERS
from tests.fixtures.planning import (
    MONDAY,
    PROPOSED_GOAL,
    constraints_document,
    day_of_week,
    session,
    week,
)
from tests.fixtures.scripted_model import ScriptedModel

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

SPIKE = RunningSessionSpike.load(RULES_DIR)
"""Run spike rule."""

CONSTRAINTS = AthleteConstraints.model_validate(constraints_document())
"""Invented constraints: a Tuesday practice and a Thursday match."""

WEDNESDAY = day_of_week(2)
"""The day the invented week is planned again."""

SO_FAR = WeekSoFar(
    plans_from=WEDNESDAY,
    active_days=[MONDAY],
    running_km=10.0,
    running_km_planned_today=0,
    runs_without_distance=0,
    running_commitments_today=[],
    strength_sessions=1,
)
"""A 10 km run and the strength session done on Monday; Tuesday's practice skipped."""

HISTORY = History(
    hard_days=[],
    unrated_sessions=0,
    runs=[
        DatedRun(day=day_of_week(offset - 7 * weeks_ago), distance_km=10, label="earlier")
        for weeks_ago in range(1, 5)
        for offset in (0, 2, 4, 6)
    ],
    data_since=day_of_week(-28),
    unavailable_days=[],
    week_so_far=SO_FAR,
)
"""Nothing hard before, 40 km of running a week: a 48 km cap, 38 km left after Monday."""

PREVIOUS = week(
    CONSTRAINTS,
    [
        session(0, km=10, title="Monday run"),
        session(0, sport=Sport.STRENGTH, zone=1, minutes=30, km=None, title="Strength"),
        session(2, km=8, title="Wednesday run"),
        session(5, sport=Sport.ROAD_CYCLING, km=None, minutes=60, title="Saturday ride"),
    ],
)
"""The current version: a run and strength on Monday, a run Wednesday, a ride Saturday."""

ANNOUNCED = SessionFact(
    message_id="message-1",
    status=SessionStatus.ANNOUNCED,
    day=WEDNESDAY,
    sport=Sport.INDOOR_CYCLING,
    label="home trainer with Camille Exemple",
    duration_minutes=60,
    intensity=Intensity.MODERATE,
    effort=None,
    in_group=False,
)
"""An indoor ride the athlete announced for Wednesday, named in their own words."""

EARLIER = SessionFact(
    message_id="message-0",
    status=SessionStatus.ANNOUNCED,
    day=MONDAY,
    sport=Sport.RUNNING,
    label=None,
    duration_minutes=None,
    intensity=None,
    effort=None,
    in_group=None,
)
"""A run announced for Monday, a day already past."""


def _whole() -> PlanningContext:
    """Build the context of the whole invented week.

    Returns:
        The context.
    """
    return build_context(
        MONDAY,
        CONSTRAINTS,
        commitments_on(CONSTRAINTS, week_days(MONDAY)),
        [],
        [],
        [],
        None,
        None,
        RULES,
        SPIKE,
        HISTORY,
        [],
        None,
        None,
        None,
    )


def _context(extra: Sequence[Fact] = ()) -> ReplanningContext:
    """Build the context of the invented week planned again on its Wednesday.

    Args:
        extra: Facts recorded besides the announced sessions.

    Returns:
        The context.
    """
    facts = [ANNOUNCED, EARLIER, *extra]
    return build_replanning_context(_whole(), WEDNESDAY, SO_FAR, facts, PREVIOUS)


def _ride(weekday: str, sport: str = "indoor_cycling") -> dict[str, Any]:
    """Build a ride as the model writes it.

    Args:
        weekday: Its weekday.
        sport: Its sport.

    Returns:
        The session.
    """
    return {
        "weekday": weekday,
        "slot": "morning",
        "sport": sport,
        "title": f"Ride {weekday}",
        "purpose": "Endurance",
        "zone": 2,
        "duration_minutes": 60,
        "distance_km": None,
        "is_key": False,
        "description": "Easy ride",
    }


def _replan(
    tmp_path: Path, *answers: list[dict[str, Any]], extra: Sequence[Fact] = ()
) -> tuple[Proposal, ScriptedModel]:
    """Plan the invented week again from Wednesday with scripted answers.

    Args:
        tmp_path: Folder for the usage log.
        *answers: Sessions of each answer of the model, in order.
        extra: Facts recorded besides the announced sessions.

    Returns:
        The proposal and the model.
    """
    model = ScriptedModel(
        [
            json.dumps({"goal": PROPOSED_GOAL, "sessions": sessions, "rationale": "What changed"})
            for sessions in answers
        ]
    )
    gateway = ModelGateway(
        model,
        PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS),
        LocalUsageLog(tmp_path / "usage.jsonl", WriteLock(tmp_path)),
    )

    def check(plan: WeekPlan) -> Any:
        """Check with the invented constraints and the week so far.

        Args:
            plan: The plan.

        Returns:
            The report.
        """
        return check_week(plan, CONSTRAINTS, RULES, SPIKE, HISTORY, [], [])

    commitments = commitments_on(CONSTRAINTS, week_days(MONDAY))
    proposal = replan_week(_context(extra), WEDNESDAY, PREVIOUS, commitments, gateway, check)
    return proposal, model


def test_the_context_holds_the_week_so_far_and_what_is_announced_from_today() -> None:
    """Monday trained, Tuesday rest, no running left; Monday's announcement is past."""
    context = _context()

    assert context.plans_from is Weekday.WEDNESDAY
    assert context.done_this_week.days_with_a_session == [Weekday.MONDAY]
    assert context.done_this_week.rest_days == 1
    assert context.done_this_week.running_km_left_this_week == 38
    assert [(a.weekday, a.sport) for a in context.announced_sessions] == [
        (Weekday.WEDNESDAY, Sport.INDOOR_CYCLING)
    ]
    assert [s.title for s in context.previous_sessions] == ["Wednesday run", "Saturday ride"]


def test_the_athlete_words_for_an_announced_session_never_reach_the_model() -> None:
    """The label of an announced session may name people: it is left out."""
    assert "Camille Exemple" not in _context().model_dump_json()


def test_the_days_past_are_kept_and_the_rest_comes_from_the_model(tmp_path: Path) -> None:
    """Monday's sessions and Tuesday's practice stay; Wednesday on comes from the answer."""
    proposal, model = _replan(tmp_path, [_ride("wednesday"), _ride("saturday", "road_cycling")])

    assert proposal.plan is not None
    assert [s.title for s in proposal.plan.sessions] == [
        "Monday run",
        "Strength",
        "Ride wednesday",
        "Ride saturday",
    ]
    assert proposal.plan.commitments == PREVIOUS.commitments
    assert model.received[0][0].content == REPLANNING_INSTRUCTIONS


def test_the_model_sees_the_current_goal_and_the_new_version_carries_its_own(
    tmp_path: Path,
) -> None:
    """The context holds the current version's goal; the replan stores the model's goal."""
    goal = WeekGoal.model_validate(PROPOSED_GOAL)
    whole = _whole()
    with_goal = PREVIOUS.model_copy(update={"goal": goal})

    context = build_replanning_context(whole, WEDNESDAY, SO_FAR, [], with_goal)
    proposal, _ = _replan(tmp_path, [_ride("wednesday")])

    assert context.previous_goal == goal
    assert build_replanning_context(whole, WEDNESDAY, SO_FAR, [], None).previous_goal is None
    assert proposal.plan is not None
    assert proposal.plan.goal == goal


def test_a_session_on_a_day_past_goes_back_to_the_model(tmp_path: Path) -> None:
    """A ride placed on Tuesday is refused by shape, then the repaired week passes."""
    proposal, model = _replan(tmp_path, [_ride("tuesday")], [_ride("wednesday")])

    assert proposal.plan is not None
    assert [a.violations[0].check for a in proposal.attempts[:1]] == [Check.PLAN_SHAPE]
    assert "Tuesday" in model.received[1][-1].content


def test_only_the_days_whose_sessions_differ_are_changed() -> None:
    """Wednesday's run becomes a ride; Saturday stays; Monday, past, is never listed."""
    replanned = PREVIOUS.model_copy(
        update={
            "sessions": [
                *[s for s in PREVIOUS.sessions if s.day != WEDNESDAY],
                session(2, sport=Sport.INDOOR_CYCLING, km=None, minutes=60, title="Ride"),
            ]
        }
    )

    assert changed_days(PREVIOUS, replanned, WEDNESDAY) == [WEDNESDAY]
    assert changed_days(None, replanned, WEDNESDAY) == [WEDNESDAY, day_of_week(5)]


def test_a_week_without_plan_keeps_the_commitments_of_its_days_past(tmp_path: Path) -> None:
    """Replanned without a current version, Tuesday's practice is still placed."""
    model = ScriptedModel(
        [json.dumps({"goal": PROPOSED_GOAL, "sessions": [_ride("wednesday")], "rationale": "New"})]
    )
    gateway = ModelGateway(
        model,
        PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS),
        LocalUsageLog(tmp_path / "usage.jsonl", WriteLock(tmp_path)),
    )
    commitments = commitments_on(CONSTRAINTS, week_days(MONDAY))

    proposal = replan_week(
        _context(),
        WEDNESDAY,
        None,
        commitments,
        gateway,
        lambda plan: check_week(plan, CONSTRAINTS, RULES, SPIKE, HISTORY, [], []),
    )

    assert proposal.plan is not None
    assert proposal.plan.commitments == commitments


def test_a_restored_version_keeps_the_days_past_and_brings_back_the_days_to_come() -> None:
    """Monday stays as it is now; from Wednesday the earlier sessions and goal come back."""
    goal = WeekGoal.model_validate(PROPOSED_GOAL)
    earlier = PREVIOUS.model_copy(update={"goal": goal, "rationale": "Earlier intent"})
    latest = week(
        CONSTRAINTS,
        [
            session(0, km=12, title="Monday run done longer"),
            session(3, km=6, title="Thursday run"),
        ],
    )
    to_come = [c for c in latest.commitments if c.day >= WEDNESDAY]

    plan = restored(latest, earlier, WEDNESDAY, to_come)

    assert [s.title for s in plan.sessions] == [
        "Monday run done longer",
        "Wednesday run",
        "Saturday ride",
    ]
    assert plan.commitments == latest.commitments
    assert plan.goal == goal
    assert plan.rationale == "Earlier intent"


def test_the_running_still_planned_today_is_told_apart_from_the_running_done() -> None:
    """A 10 km run done and a 6 km run still planned tonight: both counted, said apart."""
    so_far = SO_FAR.model_copy(
        update={"running_km": 16.0, "running_km_planned_today": 6.0, "runs_without_distance": 1}
    )

    context = build_replanning_context(_whole(), WEDNESDAY, so_far, [], PREVIOUS)

    done = context.done_this_week
    assert (done.running_km, done.running_km_still_planned_today) == (10, 6)
    assert done.runs_without_distance == 1
    assert done.running_km_left_this_week == context.rules.max_running_km_this_week - 16


SKIPPED_RIDE = SkippedSessionFact(
    message_id="tap", day=WEDNESDAY, sport=Sport.INDOOR_CYCLING, slot=Slot.MORNING
)
"""The ride of Wednesday, skipped from the brief."""


def test_a_skipped_session_is_told_to_the_model() -> None:
    """The model sees the ride skipped on Wednesday, and nothing of the tap."""
    context = _context([SKIPPED_RIDE])

    assert [(s.weekday, s.sport) for s in context.skipped_sessions] == [
        (Weekday.WEDNESDAY, Sport.INDOOR_CYCLING)
    ]
    assert "tap" not in context.model_dump_json()


def test_a_skipped_session_planned_again_on_its_day_goes_back_to_the_model(
    tmp_path: Path,
) -> None:
    """A ride placed again on the Wednesday it was skipped is refused, then moved."""
    proposal, model = _replan(
        tmp_path, [_ride("wednesday")], [_ride("thursday")], extra=[SKIPPED_RIDE]
    )

    assert proposal.plan is not None
    assert [a.violations[0].check for a in proposal.attempts[:1]] == [Check.PLAN_SHAPE]
    assert "skipped" in model.received[1][-1].content


def test_a_session_of_the_skipped_sport_in_another_part_of_the_day_is_kept(
    tmp_path: Path,
) -> None:
    """The morning ride skipped, an evening ride that day is not refused."""
    evening = {**_ride("wednesday"), "slot": "evening"}

    proposal, _ = _replan(tmp_path, [evening], extra=[SKIPPED_RIDE])

    assert proposal.plan is not None
    assert len(proposal.attempts) == 1
