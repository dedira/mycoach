"""Unit tests for the brief of the day."""

import datetime as dt
from pathlib import Path

from mycoach.activities import SportFamily
from mycoach.brief import SessionState, brief_of, todays_sessions
from mycoach.constraints import AthleteConstraints
from mycoach.days import Slot
from mycoach.facts import (
    Fact,
    Intensity,
    SessionFact,
    SessionStatus,
    SkippedSessionFact,
    Sport,
)
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.plan_store import PlanAuthor, StoredPlan
from mycoach.planning_rules import PlanningRules
from tests.fixtures.planning import constraints_document, day_of_week, session, week

RULES = PlanningRules.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real coaching rules of the repository."""

WEDNESDAY = day_of_week(2)
"""Today in every test."""


def _stored() -> StoredPlan:
    """Store the invented week: an easy run and a strength session on Wednesday.

    Returns:
        Its second version, by the coach.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(
        constraints,
        [
            session(0, zone=2, title="Monday run"),
            session(2, zone=2, title="Easy run"),
            session(2, sport=Sport.STRENGTH, zone=1, minutes=30, km=None, title="Calf work"),
        ],
    )
    created = dt.datetime.combine(WEDNESDAY, dt.time(8), tzinfo=dt.UTC)
    return StoredPlan(version=2, created_at=created, author=PlanAuthor.COACH, plan=plan)


def _ride_done() -> SessionLoad:
    """Build a ride done this morning.

    Returns:
        Its load.
    """
    return SessionLoad(
        day=WEDNESDAY,
        sport="road_cycling",
        sport_family=SportFamily.CYCLING,
        on_foot=False,
        is_run=False,
        origin=LoadOrigin.REPORTED,
        activity_id=None,
        session_id=None,
        water_polo_kind=None,
        duration_minutes=60,
        effort=4,
        effort_source=EffortSource.RATED,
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


def test_the_brief_holds_todays_sessions_with_their_band_and_purpose() -> None:
    """Wednesday's run and strength come in the version's order, with their bands."""
    brief = brief_of(_stored(), WEDNESDAY, [], [], RULES)

    assert [(s.index, s.title, s.band) for s in brief.sessions] == [
        (0, "Easy run", Intensity.EASY),
        (1, "Calf work", Intensity.EASY),
    ]
    assert all(s.state is SessionState.PLANNED for s in brief.sessions)
    assert brief.plan_version == 2
    assert [c.name for c in brief.commitments] == []
    assert brief.rationale == "Intent of the week"


def test_a_session_skipped_or_done_today_says_so() -> None:
    """The run skipped from the brief, a strength session done: each says where it stands."""
    strength = _ride_done().model_copy(
        update={"sport": "strength", "sport_family": SportFamily.STRENGTH}
    )
    facts: list[Fact] = [
        SkippedSessionFact(message_id="tap", day=WEDNESDAY, sport=Sport.RUNNING, slot=Slot.MORNING)
    ]

    brief = brief_of(_stored(), WEDNESDAY, [strength], facts, RULES)

    assert [s.state for s in brief.sessions] == [SessionState.SKIPPED, SessionState.DONE]


def test_the_brief_shows_what_was_done_and_announced_today() -> None:
    """A ride done this morning, a swim announced for tonight, without the athlete's words."""
    swim = SessionFact(
        message_id="m",
        status=SessionStatus.ANNOUNCED,
        day=WEDNESDAY,
        sport=Sport.SWIMMING,
        label="with Camille",
        duration_minutes=40,
        intensity=None,
        effort=None,
        in_group=True,
    )

    brief = brief_of(_stored(), WEDNESDAY, [_ride_done()], [swim], RULES)

    assert [(d.sport, d.effort) for d in brief.done] == [("road_cycling", 4)]
    assert [(a.sport, a.duration_minutes) for a in brief.announced] == [(Sport.SWIMMING, 40)]
    assert "Camille" not in brief.model_dump_json()


def test_todays_sessions_are_found_by_their_place_in_the_version() -> None:
    """The actions name a session by its place among today's: Wednesday's two."""
    assert todays_sessions(_stored(), WEDNESDAY) == [1, 2]


def _two_rides() -> StoredPlan:
    """Store a Wednesday with a road ride in the morning and an indoor ride in the evening.

    Returns:
        The version.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(
        constraints,
        [
            session(2, sport=Sport.ROAD_CYCLING, zone=2, km=None, title="Road ride"),
            session(
                2,
                sport=Sport.INDOOR_CYCLING,
                zone=3,
                km=None,
                slot=Slot.EVENING,
                title="Indoor ride",
            ),
        ],
    )
    created = dt.datetime.combine(WEDNESDAY, dt.time(8), tzinfo=dt.UTC)
    return StoredPlan(version=1, created_at=created, author=PlanAuthor.COACH, plan=plan)


def test_two_sessions_of_one_family_are_done_or_skipped_one_at_a_time() -> None:
    """A ride done marks the first ride done; the evening ride skipped is the only one."""
    skip = SkippedSessionFact(
        message_id="tap", day=WEDNESDAY, sport=Sport.INDOOR_CYCLING, slot=Slot.EVENING
    )

    done_one = brief_of(_two_rides(), WEDNESDAY, [_ride_done()], [], RULES)
    skipped_one = brief_of(_two_rides(), WEDNESDAY, [], [skip], RULES)

    assert [s.state for s in done_one.sessions] == [SessionState.DONE, SessionState.PLANNED]
    assert [s.state for s in skipped_one.sessions] == [SessionState.PLANNED, SessionState.SKIPPED]


def test_a_ride_done_goes_to_the_ride_not_skipped() -> None:
    """The morning ride skipped, one ride done: the evening ride is done, not the skipped one."""
    skip = SkippedSessionFact(
        message_id="tap", day=WEDNESDAY, sport=Sport.ROAD_CYCLING, slot=Slot.MORNING
    )

    brief = brief_of(_two_rides(), WEDNESDAY, [_ride_done()], [skip], RULES)

    assert [s.state for s in brief.sessions] == [SessionState.SKIPPED, SessionState.DONE]


def test_a_session_skipped_then_done_is_done() -> None:
    """The only ride of the day skipped, then ridden after all: it is done."""
    rides = _two_rides()
    morning_only = rides.model_copy(
        update={"plan": rides.plan.model_copy(update={"sessions": rides.plan.sessions[:1]})}
    )
    skip = SkippedSessionFact(
        message_id="tap", day=WEDNESDAY, sport=Sport.ROAD_CYCLING, slot=Slot.MORNING
    )

    brief = brief_of(morning_only, WEDNESDAY, [_ride_done()], [skip], RULES)

    assert [s.state for s in brief.sessions] == [SessionState.DONE]
