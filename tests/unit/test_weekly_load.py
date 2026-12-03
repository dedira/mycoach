"""Unit tests for the load of each calendar week, done and targeted by its plan."""

import datetime as dt
from pathlib import Path

from mycoach.activities import SportFamily
from mycoach.constraints import AthleteConstraints
from mycoach.facts import Intensity, Sport
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors
from mycoach.weekly_load import PlanVersion, weekly_loads
from tests.fixtures.planning import MONDAY, constraints_document, day_of_week, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules: zone 2 is easy, zone 4 high."""

ANCHORS = RpeCategoryAnchors.load(RULES_DIR)
"""Effort of each band: easy 2, moderate 5, high 8."""

LAST_MONDAY = MONDAY - dt.timedelta(days=7)
"""The week before the invented one, without plan."""

WEDNESDAY = day_of_week(2)
"""Today: the invented week is in progress."""


def _done(day: dt.date, systemic: float | None, km: float | None) -> SessionLoad:
    """Build a run done.

    Args:
        day: Its day.
        systemic: Its systemic load, None when unknown.
        km: Its distance, None when unknown.

    Returns:
        Its load.
    """
    return SessionLoad(
        day=day,
        sport="running",
        sport_family=SportFamily.RUNNING,
        on_foot=True,
        is_run=True,
        origin=LoadOrigin.RECORDED,
        activity_id=f"run-{day}",
        session_id=None,
        water_polo_kind=None,
        duration_minutes=45,
        effort=None if systemic is None else 5,
        effort_source=EffortSource.UNKNOWN if systemic is None else EffortSource.RATED,
        lowest_effort=None,
        highest_effort=None,
        systemic_load=systemic,
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=km,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def _plan(monday: dt.date) -> PlanVersion | None:
    """Give the invented week a plan: an easy run of 45 min and 8 km, and a high one.

    The constraints add a moderate practice of 75 min and a match without intensity.

    Args:
        monday: The week's Monday.

    Returns:
        Version 2 of the plan for the invented week, none for the others.
    """
    if monday != MONDAY:
        return None
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(constraints, [session(0, zone=2), session(4, zone=4, minutes=60, km=12)])
    return PlanVersion(version=2, plan=plan)


def test_each_week_sums_its_load_and_sets_it_against_its_plan() -> None:
    """The week in progress counts up to today; the target adds sessions and commitments."""
    sessions = [
        _done(LAST_MONDAY, 200, 10),
        _done(MONDAY, 225, 8),
        _done(day_of_week(1), None, 5),
        _done(day_of_week(4), 300, 12),
    ]

    before, current = weekly_loads(
        [LAST_MONDAY, MONDAY], WEDNESDAY, sessions, _plan, RULES, ANCHORS
    )

    assert (before.is_current, before.systemic_load, before.target) == (False, 200, None)
    assert (current.is_current, current.systemic_load, current.unknown_sessions) == (True, 225, 1)
    assert current.on_foot_km == 13
    assert current.target is not None
    easy = ANCHORS.for_intensity(Intensity.EASY).rpe
    high = ANCHORS.for_intensity(Intensity.HIGH).rpe
    moderate = ANCHORS.for_intensity(Intensity.MODERATE).rpe
    assert current.target.systemic_load == 45 * easy + 60 * high + 75 * moderate
    assert (current.target.on_foot_km, current.target.untargeted_commitments) == (20, 1)
    assert current.target.plan_version == 2


def test_a_session_planned_off_foot_adds_no_target_distance() -> None:
    """A ride adds to the target load, not to the distance on foot."""
    constraints = AthleteConstraints.model_validate(constraints_document())
    ride = session(2, sport=Sport.ROAD_CYCLING, zone=2, minutes=60, km=None)
    plan = PlanVersion(version=1, plan=week(constraints, [ride]))

    [current] = weekly_loads([MONDAY], WEDNESDAY, [], lambda _: plan, RULES, ANCHORS)

    assert current.target is not None
    assert current.target.on_foot_km == 0


def test_a_hike_counts_on_foot_and_a_session_of_today_is_done() -> None:
    """A planned hike adds its distance on foot; a run of today counts as done."""
    constraints = AthleteConstraints.model_validate(constraints_document())
    hike = session(5, sport=Sport.HIKING, zone=1, minutes=120, km=10)
    plan = PlanVersion(version=1, plan=week(constraints, [hike]))

    [current] = weekly_loads(
        [MONDAY], WEDNESDAY, [_done(WEDNESDAY, 100, 6)], lambda _: plan, RULES, ANCHORS
    )

    assert current.target is not None
    assert current.target.on_foot_km == 10
    assert (current.systemic_load, current.on_foot_km) == (100, 6)


def test_sessions_on_foot_without_distance_are_counted_apart() -> None:
    """A hike planned and a run done without distance are said, not counted as 0 km."""
    constraints = AthleteConstraints.model_validate(constraints_document())
    hike = session(5, sport=Sport.HIKING, zone=1, minutes=120, km=None)
    plan = PlanVersion(version=1, plan=week(constraints, [hike]))

    [current] = weekly_loads(
        [MONDAY], WEDNESDAY, [_done(MONDAY, 100, None)], lambda _: plan, RULES, ANCHORS
    )

    assert (current.on_foot_km, current.on_foot_without_distance) == (0, 1)
    assert current.target is not None
    assert (current.target.on_foot_km, current.target.on_foot_without_distance) == (0, 1)
