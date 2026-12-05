"""Unit tests for proposing a week through the reasoning model, with a scripted model."""

import datetime as dt
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from mycoach.activities import SportFamily
from mycoach.athlete_sports import AthleteSports
from mycoach.constraints import AthleteConstraints, CommitmentKind
from mycoach.facts import Sport
from mycoach.guardrail_report import Check, History
from mycoach.guardrails import check_week
from mycoach.knowledge import PLANNING_CARDS, planning_knowledge
from mycoach.language_model import MessageRole
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.model_gateway import ModelGateway
from mycoach.planning import (
    MAX_PROPOSALS,
    ProposedWeek,
    build_context,
    propose_week,
    to_plan,
)
from mycoach.planning_context import PlanningContext
from mycoach.planning_rules import PlanningRules
from mycoach.privacy import PersonalIdentifiers
from mycoach.races import RacePriority, TargetRace
from mycoach.rules import RunningSessionSpike
from mycoach.usage_log import LocalUsageLog
from mycoach.week_plan import commitments_on, week_days
from mycoach.write_lock import WriteLock
from tests.fixtures.extraction import SYNTHETIC_IDENTIFIERS
from tests.fixtures.planning import MONDAY, PROPOSED_GOAL, constraints_document
from tests.fixtures.scripted_model import ScriptedModel

ROOT = Path(__file__).parents[2]
"""Repository root."""

RULES = PlanningRules.load(ROOT / "knowledge" / "rules")
"""Planning rules."""

SPIKE = RunningSessionSpike.load(ROOT / "knowledge" / "rules")
"""Run spike rule."""

CONSTRAINTS = AthleteConstraints.model_validate(constraints_document())
"""Invented constraints: a Tuesday practice and a Thursday match."""

COMMITMENTS = commitments_on(CONSTRAINTS, week_days(MONDAY))
"""Commitments of the invented week."""

HISTORY = History(
    hard_days=[],
    unrated_sessions=0,
    runs=[],
    data_since=None,
    unavailable_days=[MONDAY],
    week_so_far=None,
)
"""Nothing before the week; Monday said unavailable."""


def _session(weekday: str, zone: int = 2, minutes: int = 45) -> dict[str, Any]:
    """Build a proposed ride.

    Args:
        weekday: Its weekday.
        zone: Its zone.
        minutes: Its duration.

    Returns:
        The session, as the model writes it.
    """
    return {
        "weekday": weekday,
        "slot": "morning",
        "sport": "road_cycling",
        "title": f"Ride {weekday}",
        "purpose": "Endurance",
        "zone": zone,
        "duration_minutes": minutes,
        "distance_km": None,
        "is_key": False,
        "description": "Easy ride",
    }


STRENGTH = {
    **_session("friday", zone=1, minutes=30),
    "sport": "strength",
    "title": "Calf and ankle",
}
"""The weekly strength session the rules require."""


def _week(*sessions: dict[str, Any]) -> str:
    """Write a proposed week as the model answers it, with the strength session.

    Args:
        sessions: The other sessions.

    Returns:
        The answer text.
    """
    return json.dumps(
        {"goal": PROPOSED_GOAL, "sessions": [*sessions, STRENGTH], "rationale": "Intent"}
    )


def _context() -> PlanningContext:
    """Build the context of the invented week.

    Returns:
        The context.
    """
    race = TargetRace(
        name="Secret race name",
        sport=Sport.TRAIL_RUNNING,
        date=dt.date(2030, 4, 7),
        start=None,
        distance_km=43,
        climb_m=1500,
        priority=RacePriority.A,
    )
    return build_context(
        MONDAY,
        CONSTRAINTS,
        COMMITMENTS,
        HISTORY.unavailable_days,
        [race],
        [],
        {"note": "Coached by Camille Exemple"},
        None,
        RULES,
        SPIKE,
        HISTORY,
        planning_knowledge(ROOT / "knowledge"),
        None,
        None,
        None,
    )


def _propose(tmp_path: Path, contents: Sequence[str]) -> tuple[Any, ScriptedModel]:
    """Propose the invented week with scripted answers.

    Args:
        tmp_path: Folder for the usage log.
        contents: Answers of the model, in order.

    Returns:
        The proposal and the model.
    """
    model = ScriptedModel(contents)
    gateway = ModelGateway(
        model,
        PersonalIdentifiers(identifiers=SYNTHETIC_IDENTIFIERS),
        LocalUsageLog(tmp_path / "usage.jsonl", WriteLock(tmp_path)),
    )

    def check(plan: Any) -> Any:
        """Check with the invented constraints.

        Args:
            plan: The plan.

        Returns:
            The report.
        """
        return check_week(plan, CONSTRAINTS, RULES, SPIKE, HISTORY, [], [])

    return propose_week(_context(), COMMITMENTS, gateway, check), model


def test_the_context_holds_what_code_computed_and_no_race_name() -> None:
    """Days, commitments, unavailable days, first hard zones; the race name is left out."""
    context = _context()

    assert [d.athlete_cannot_train for d in context.days][:2] == [True, False]
    assert [c.kind for c in context.days[1].commitments] == [CommitmentKind.PRACTICE]
    assert (context.rules.hard_from_zone, context.rules.hard_run_from_zone) == (3, 4)
    assert context.races[0].weeks_until == 12
    assert "Secret race name" not in context.model_dump_json()
    assert len(context.knowledge) == len(PLANNING_CARDS)


def test_a_proposal_becomes_a_plan_with_dates_and_the_commitments() -> None:
    """Weekdays become dates of the week; commitments come from code."""
    proposed = ProposedWeek.model_validate_json(_week(_session("sunday")))

    plan = to_plan(proposed, MONDAY, COMMITMENTS)

    assert plan.sessions[0].day == dt.date(2030, 1, 13)
    assert plan.commitments == COMMITMENTS


def test_a_rejected_proposal_is_repaired_with_the_rules_it_breaks(tmp_path: Path) -> None:
    """A week on the unavailable Monday is sent back; the repaired week is accepted."""
    proposal, model = _propose(tmp_path, [_week(_session("monday")), _week(_session("wednesday"))])

    assert proposal.plan is not None
    assert [s.day for s in proposal.plan.sessions] == [dt.date(2030, 1, 9), dt.date(2030, 1, 11)]
    assert [[v.check for v in a.violations] for a in proposal.attempts] == [
        [Check.AVAILABILITY],
        [],
    ]
    repair = model.received[1][-1]
    assert repair.role is MessageRole.USER
    assert "Monday" in repair.content and Check.AVAILABILITY in repair.content


def test_no_week_is_accepted_after_the_last_proposal(tmp_path: Path) -> None:
    """When every proposal breaks a rule, no plan comes out."""
    proposal, _ = _propose(tmp_path, [_week(_session("monday"))] * MAX_PROPOSALS)

    assert proposal.plan is None
    assert len(proposal.attempts) == MAX_PROPOSALS
    assert not proposal.report.passes


def test_the_instructions_and_context_open_the_conversation(tmp_path: Path) -> None:
    """The system message names no athlete; the user message is the context."""
    _, model = _propose(tmp_path, [_week()])

    system, user = model.received[0]
    assert system.role is MessageRole.SYSTEM
    assert PlanningContext.model_validate_json(user.content).week_start == MONDAY


def test_no_week_of_history_means_no_running_in_the_context() -> None:
    """Without a week of history, the model is told 0 km of running."""
    rules = _context().rules

    assert (rules.baseline_weekly_running_km, rules.max_running_km_this_week) == (None, 0.0)


def test_identifiers_in_the_references_never_reach_the_model(tmp_path: Path) -> None:
    """An identifier written in the free-form references is removed before the call."""
    _, model = _propose(tmp_path, [_week()])

    sent = model.received[0][1].content
    assert "Camille" not in sent
    assert "Exemple" not in sent


def test_commitment_names_and_activity_ids_are_not_sent() -> None:
    """The model gets kind, sport and time of commitments, and day and distance of runs."""
    sent = _context().model_dump_json()

    assert "Practice" not in sent
    assert '"label"' not in sent


def test_a_week_of_the_wrong_shape_is_sent_back_with_the_reason(tmp_path: Path) -> None:
    """A run without distance is refused with the reason, then repaired."""
    run = {**_session("wednesday"), "sport": "running"}
    proposal, model = _propose(tmp_path, [_week(run), _week(_session("wednesday"))])

    assert proposal.plan is not None
    assert [a.violations[0].check for a in proposal.attempts[:1]] == [Check.PLAN_SHAPE]
    assert "a run needs a planned distance" in model.received[1][-1].content


def _recent(day: dt.date, effort: int, source: EffortSource) -> SessionLoad:
    """Build a recent ride with its effort and where it comes from.

    Args:
        day: Its day.
        effort: Its effort.
        source: Where the effort comes from.

    Returns:
        The session's load.
    """
    return SessionLoad(
        day=day,
        sport="indoor_cycling",
        sport_family=SportFamily.CYCLING,
        on_foot=False,
        is_run=False,
        origin=LoadOrigin.RECORDED,
        activity_id=f"ride-{day}",
        session_id=None,
        water_polo_kind=None,
        duration_minutes=45,
        effort=effort,
        effort_source=source,
        lowest_effort=None,
        highest_effort=None,
        systemic_load=None,
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=None,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def test_the_model_is_told_whether_a_recent_effort_was_given_or_estimated() -> None:
    """A rated ride and a ride estimated from its heart rate carry their source."""
    sessions = [
        _recent(MONDAY - dt.timedelta(days=3), 7, EffortSource.RATED),
        _recent(MONDAY - dt.timedelta(days=2), 5, EffortSource.HEART_RATE),
    ]

    context = build_context(
        MONDAY,
        CONSTRAINTS,
        COMMITMENTS,
        HISTORY.unavailable_days,
        [],
        sessions,
        {},
        None,
        RULES,
        SPIKE,
        HISTORY,
        planning_knowledge(ROOT / "knowledge"),
        None,
        None,
        None,
    )

    assert [(s.effort, s.effort_source) for s in context.recent_sessions] == [
        (7, EffortSource.RATED),
        (5, EffortSource.HEART_RATE),
    ]


@pytest.mark.parametrize(
    "listed", [[], [{"sport": "trail_running", "role": "goal", "level": "advanced"}]]
)
def test_a_sports_file_listing_none_is_given_as_not_said(listed: list[dict[str, str]]) -> None:
    """The planner reads the sports only when the athlete said at least one."""
    sports = AthleteSports.model_validate({"schema_version": 1, "sports": listed})

    context = build_context(
        MONDAY,
        CONSTRAINTS,
        COMMITMENTS,
        HISTORY.unavailable_days,
        [],
        [],
        {},
        None,
        RULES,
        SPIKE,
        HISTORY,
        planning_knowledge(ROOT / "knowledge"),
        sports,
        None,
        None,
    )

    assert context.sports == (sports.sports or None)
