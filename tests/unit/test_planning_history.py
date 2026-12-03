"""Unit tests for gathering what comes before a planned week."""

import datetime as dt
from pathlib import Path

from mycoach.activities import Activity, SportFamily
from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.facts import Intensity, Sport
from mycoach.guardrail_report import WeekSoFar
from mycoach.load import EffortSource, LoadOrigin, SessionLoad
from mycoach.planning_history import first_day_to_plan, history_before
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors, RunningSessionSpike
from mycoach.week_plan import PlannedCommitment, commitments_on, week_days
from tests.fixtures.planning import MONDAY, constraints_document, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

ANCHORS = RpeCategoryAnchors.load(RULES_DIR)
"""Effort bands."""

SPIKE = RunningSessionSpike.load(RULES_DIR)
"""Run spike rule."""

NEXT_MONDAY = MONDAY + dt.timedelta(days=7)
"""Monday of the week after the invented one."""


def _done(day: dt.date, effort: int | None) -> SessionLoad:
    """Build a session done, with its effort.

    Args:
        day: Its day.
        effort: Its effort, None when unrated.

    Returns:
        The session's load.
    """
    return SessionLoad(
        day=day,
        sport="running",
        sport_family=SportFamily.RUNNING,
        on_foot=True,
        is_run=True,
        origin=LoadOrigin.RECORDED,
        activity_id=f"done-{day}",
        session_id=None,
        water_polo_kind=None,
        duration_minutes=45,
        effort=effort,
        effort_source=EffortSource.UNKNOWN if effort is None else EffortSource.RATED,
        lowest_effort=None,
        highest_effort=None,
        systemic_load=None,
        trimp=None,
        heart_rate_outside_profile=False,
        heart_rate_effort=None,
        distance_km=8,
        elevation_gain_m=None,
        elevation_loss_m=None,
    )


def _activity(day: dt.date, km: float, family: SportFamily = SportFamily.RUNNING) -> Activity:
    """Build a recorded activity.

    Args:
        day: Its day.
        km: Its distance.
        family: Its sport family.

    Returns:
        The activity.
    """
    return Activity(
        source="test",
        source_id=f"activity-{day}-{km}",
        name=None,
        sport=family.value,
        sport_family=family,
        start_local=dt.datetime.combine(day, dt.time(8)),
        duration_s=3600,
        moving_duration_s=None,
        distance_m=km * 1000,
        elevation_gain_m=None,
        elevation_loss_m=None,
        min_elevation_m=None,
        max_elevation_m=None,
        average_hr_bpm=None,
        max_hr_bpm=None,
        normalized_power_w=None,
    )


def test_hard_and_unrated_sessions_inside_the_window_only() -> None:
    """Sessions of the 6 days before count: RPE 7 is hard, RPE 3 is not, unrated is counted."""
    done = [
        _done(MONDAY - dt.timedelta(days=7), 9),
        _done(MONDAY - dt.timedelta(days=6), 7),
        _done(MONDAY - dt.timedelta(days=3), 3),
        _done(MONDAY - dt.timedelta(days=1), None),
        _done(MONDAY - dt.timedelta(days=2), 0),
    ]

    history = history_before(MONDAY, MONDAY, MONDAY, done, [], None, RULES, ANCHORS, SPIKE, [])

    assert history.hard_days == [MONDAY - dt.timedelta(days=6)]
    assert history.unrated_sessions == 1


def test_runs_of_the_look_back_are_references_but_not_rides_or_old_runs() -> None:
    """Recorded runs of the 30 days before count; older runs and rides do not."""
    activities = [
        _activity(MONDAY - dt.timedelta(days=30), 20),
        _activity(MONDAY - dt.timedelta(days=31), 40),
        _activity(MONDAY - dt.timedelta(days=2), 60, SportFamily.CYCLING),
    ]

    history = history_before(
        MONDAY, MONDAY, MONDAY, [], activities, None, RULES, ANCHORS, SPIKE, []
    )

    assert [r.distance_km for r in history.runs] == [20]


def test_runs_already_done_this_week_count_for_the_current_week() -> None:
    """On Thursday, Tuesday's recorded run is a reference for the rest of the week."""
    thursday = MONDAY + dt.timedelta(days=3)
    activities = [
        _activity(MONDAY + dt.timedelta(days=1), 18),
        _activity(thursday + dt.timedelta(days=1), 99),
    ]

    history = history_before(
        MONDAY, MONDAY, thursday, [], activities, None, RULES, ANCHORS, SPIKE, []
    )

    assert [r.distance_km for r in history.runs] == [18]


def test_the_rest_of_this_week_counts_for_next_week() -> None:
    """On Thursday, today's match, Saturday's hard run and Sunday's long run count."""
    constraints = AthleteConstraints.model_validate(constraints_document())
    this_week = week(constraints, [session(5, zone=4, km=10), session(6, km=20, minutes=90)])
    thursday = MONDAY + dt.timedelta(days=3)

    history = history_before(
        NEXT_MONDAY, NEXT_MONDAY, thursday, [], [], this_week, RULES, ANCHORS, SPIKE, []
    )

    assert history.hard_days == [thursday, MONDAY + dt.timedelta(days=5)]
    assert [r.distance_km for r in history.runs] == [10, 20]


def test_a_session_planned_today_counts_beside_what_is_recorded() -> None:
    """The match planned today counts, with or without a hard run recorded today."""
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=6))
    this_week = week(constraints, [])
    sunday = MONDAY + dt.timedelta(days=6)

    planned = history_before(
        NEXT_MONDAY, NEXT_MONDAY, sunday, [], [], this_week, RULES, ANCHORS, SPIKE, []
    )
    recorded = history_before(
        NEXT_MONDAY,
        NEXT_MONDAY,
        sunday,
        [_done(sunday, 8)],
        [],
        this_week,
        RULES,
        ANCHORS,
        SPIKE,
        [],
    )

    assert planned.hard_days == [sunday]
    assert recorded.hard_days == [sunday, sunday]


def test_a_recorded_easy_run_does_not_hide_the_match_planned_tonight() -> None:
    """A session recorded today covers only planned items of its own sport family."""
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=6))
    this_week = week(constraints, [session(6, zone=4, km=10, slot=Slot.MORNING)])
    sunday = MONDAY + dt.timedelta(days=6)
    easy_run = _done(sunday, 2)

    history = history_before(
        NEXT_MONDAY, NEXT_MONDAY, sunday, [easy_run], [], this_week, RULES, ANCHORS, SPIKE, []
    )

    assert history.hard_days == [sunday]


def test_history_starts_at_the_first_activity_up_to_today() -> None:
    """The first recorded activity on or before today sets where the history starts."""
    activities = [
        _activity(MONDAY - dt.timedelta(days=9), 10, SportFamily.CYCLING),
        _activity(MONDAY - dt.timedelta(days=3), 8),
        _activity(MONDAY + dt.timedelta(days=2), 5),
    ]

    history = history_before(
        MONDAY, MONDAY, MONDAY, [], activities, None, RULES, ANCHORS, SPIKE, []
    )
    empty = history_before(MONDAY, MONDAY, MONDAY, [], [], None, RULES, ANCHORS, SPIKE, [])

    assert history.data_since == MONDAY - dt.timedelta(days=9)
    assert empty.data_since is None


def test_a_week_not_started_is_planned_from_its_monday() -> None:
    """Next week is planned whole, whatever is done today."""
    sunday = MONDAY + dt.timedelta(days=6)

    assert first_day_to_plan(NEXT_MONDAY, sunday, [_done(sunday, 3)]) == NEXT_MONDAY


def test_the_current_week_is_planned_from_today_until_a_session_is_done() -> None:
    """Wednesday is planned again until a session is done on it, then Thursday is first."""
    wednesday = MONDAY + dt.timedelta(days=2)
    tuesday_only = [_done(MONDAY + dt.timedelta(days=1), 3)]

    assert first_day_to_plan(MONDAY, wednesday, tuesday_only) == wednesday
    assert first_day_to_plan(MONDAY, wednesday, [_done(wednesday, 3)]) == wednesday + dt.timedelta(
        days=1
    )


def test_the_week_so_far_counts_what_was_done_before_the_first_day_planned() -> None:
    """Runs of Monday and Tuesday count in the week so far, with their days and hard ones."""
    tuesday = MONDAY + dt.timedelta(days=1)
    wednesday = MONDAY + dt.timedelta(days=2)
    done = [_done(MONDAY, 7), _done(tuesday, 3), _done(wednesday, 3)]

    history = history_before(
        MONDAY, wednesday, wednesday, done, [], None, RULES, ANCHORS, SPIKE, []
    )

    assert history.week_so_far == WeekSoFar(
        plans_from=wednesday,
        active_days=[MONDAY, tuesday],
        running_km=16,
        running_km_planned_today=0,
        runs_without_distance=0,
        running_commitments_today=[],
        strength_sessions=0,
    )
    assert history.hard_days == [MONDAY]


def test_a_whole_week_planned_has_no_week_so_far() -> None:
    """Next week starts on its Monday: nothing of it is past."""
    history = history_before(
        NEXT_MONDAY, NEXT_MONDAY, MONDAY, [], [], None, RULES, ANCHORS, SPIKE, []
    )

    assert history.week_so_far is None


def test_what_is_still_planned_today_counts_once_a_session_is_done() -> None:
    """A morning ride done today closes the day; the match planned tonight still counts."""
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=2))
    wednesday = MONDAY + dt.timedelta(days=2)
    this_week = week(constraints, [session(2, km=6, slot=Slot.EVENING, title="Evening run")])
    ride = _done(wednesday, 3).model_copy(
        update={"sport": "cycling", "sport_family": SportFamily.CYCLING, "is_run": False}
    )
    plans_from = first_day_to_plan(MONDAY, wednesday, [ride])

    history = history_before(
        MONDAY, plans_from, wednesday, [ride], [], this_week, RULES, ANCHORS, SPIKE, []
    )

    assert plans_from == wednesday + dt.timedelta(days=1)
    assert wednesday in history.hard_days
    assert history.week_so_far is not None
    assert history.week_so_far.running_km == 6
    assert history.week_so_far.running_km_planned_today == 6
    assert [r.label for r in history.runs] == ["Evening run"]


def test_a_run_done_without_distance_is_counted_apart() -> None:
    """A reported run without a distance is not counted as 0 km: it is counted apart."""
    tuesday = MONDAY + dt.timedelta(days=1)
    wednesday = MONDAY + dt.timedelta(days=2)
    unknown = _done(tuesday, 3).model_copy(update={"distance_km": None})

    history = history_before(
        MONDAY, wednesday, wednesday, [unknown], [], None, RULES, ANCHORS, SPIKE, []
    )

    assert history.week_so_far is not None
    assert (history.week_so_far.running_km, history.week_so_far.runs_without_distance) == (0, 1)


def test_a_hard_commitment_tonight_counts_when_the_week_has_no_plan() -> None:
    """Without a plan to read it from, tonight's declared match still counts as hard."""
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=2))
    wednesday = MONDAY + dt.timedelta(days=2)
    ride = _done(wednesday, 3).model_copy(
        update={"sport": "cycling", "sport_family": SportFamily.CYCLING, "is_run": False}
    )
    plans_from = first_day_to_plan(MONDAY, wednesday, [ride])
    tonight = commitments_on(constraints, [wednesday])

    history = history_before(
        MONDAY, plans_from, wednesday, [ride], [], None, RULES, ANCHORS, SPIKE, [], tonight
    )

    assert wednesday in history.hard_days


def test_a_running_commitment_still_to_come_today_is_named() -> None:
    """A running commitment tonight, after a morning session, is named in the week so far."""
    wednesday = MONDAY + dt.timedelta(days=2)
    club_run = PlannedCommitment(
        name="Club run",
        kind=CommitmentKind.PRACTICE,
        sport=Sport.RUNNING,
        day=wednesday,
        start=None,
        duration_minutes=60,
        intensity=Intensity.MODERATE,
    )
    plans_from = first_day_to_plan(MONDAY, wednesday, [_done(wednesday, 3)])
    swim = _done(wednesday, 3).model_copy(
        update={"sport": "swimming", "sport_family": SportFamily.SWIMMING, "is_run": False}
    )

    history = history_before(
        MONDAY, plans_from, wednesday, [swim], [], None, RULES, ANCHORS, SPIKE, [], [club_run]
    )

    assert history.week_so_far is not None
    assert history.week_so_far.running_commitments_today == ["Club run"]


def test_a_hard_commitment_declared_later_this_week_counts_for_next_week() -> None:
    """Proposing next week on a Thursday without a plan: Saturday's match is a hard day."""
    thursday = MONDAY + dt.timedelta(days=3)
    saturday = MONDAY + dt.timedelta(days=5)
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=5))
    to_come = commitments_on(constraints, [d for d in week_days(MONDAY) if d >= thursday])

    history = history_before(
        NEXT_MONDAY, NEXT_MONDAY, thursday, [], [], None, RULES, ANCHORS, SPIKE, [], to_come
    )

    assert saturday in history.hard_days
    assert history.week_so_far is None


def test_a_commitment_covered_by_a_session_done_today_counts_once() -> None:
    """A morning run done, a club run tonight: it is the run done, neither hard day nor notice."""
    wednesday = MONDAY + dt.timedelta(days=2)
    club_run = PlannedCommitment(
        name="Club run",
        kind=CommitmentKind.PRACTICE,
        sport=Sport.RUNNING,
        day=wednesday,
        start=None,
        duration_minutes=60,
        intensity=Intensity.HIGH,
    )
    done = [_done(wednesday, 3)]
    plans_from = first_day_to_plan(MONDAY, wednesday, done)

    history = history_before(
        MONDAY, plans_from, wednesday, done, [], None, RULES, ANCHORS, SPIKE, [], [club_run]
    )

    assert wednesday not in history.hard_days
    assert history.week_so_far is not None
    assert history.week_so_far.running_commitments_today == []
