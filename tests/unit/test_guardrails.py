"""Unit tests for checking a planned week against constraints and rules."""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from mycoach.constraints import AthleteConstraints, CommitmentKind
from mycoach.days import Weekday
from mycoach.facts import Sport
from mycoach.guardrails import Check, EarlierRun, check_week
from mycoach.planning_rules import PlanningRules, Zone
from mycoach.rules import RunningSessionSpike
from mycoach.week_plan import PlannedSession, WeekPlan

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

SPIKE = RunningSessionSpike.load(RULES_DIR)
"""Run spike rule."""

MONDAY = dt.date(2030, 1, 7)
"""Monday of the invented week."""

AVAILABLE_MINUTES = 90
"""Minutes available every day of the invented athlete."""

EARLIER_LONG_RUN = EarlierRun(day=MONDAY - dt.timedelta(days=6), distance_km=20)
"""The longest run of the days before the week."""


def _day(offset: int) -> dt.date:
    """Find a day of the invented week.

    Args:
        offset: 0 for Monday.

    Returns:
        The day.
    """
    return MONDAY + dt.timedelta(days=offset)


def _constraints(match_start: str | None = "20:00") -> AthleteConstraints:
    """Build invented constraints: a Tuesday practice and a Thursday match.

    Args:
        match_start: Start of the match, None when unknown.

    Returns:
        The constraints.
    """
    document: dict[str, Any] = {
        "schema_version": 1,
        "weekly_commitments": [
            {
                "name": "Practice",
                "kind": "practice",
                "sport": "water_polo",
                "weekdays": ["tuesday"],
                "start": "19:00",
                "duration_minutes": 75,
                "intensity": None,
                "skipped_dates": [],
            }
        ],
        "dated_commitments": [
            {
                "name": "Match",
                "kind": "match",
                "sport": "water_polo",
                "date": _day(3).isoformat(),
                "start": match_start,
                "duration_minutes": 60,
                "intensity": None,
            }
        ],
        "availability": {
            w.value: {"minutes": AVAILABLE_MINUTES, "slots": ["morning"]} for w in Weekday
        },
        "facilities": {
            "indoor_trainer": True,
            "treadmill": False,
            "pool": {"weekdays": [], "length_m": None},
            "hills": {"climb_m_per_session": None, "access": None},
        },
        "preferences": {"long_run_weekdays": [], "rest_weekdays": []},
    }
    return AthleteConstraints.model_validate(document)


def _session(
    offset: int,
    sport: Sport = Sport.RUNNING,
    zone: Zone = 2,
    minutes: int = 45,
    km: float | None = 8,
    commitment: CommitmentKind | None = None,
) -> PlannedSession:
    """Build a planned session of the invented week.

    Args:
        offset: Day, 0 for Monday.
        sport: Sport.
        zone: Main zone.
        minutes: Duration.
        km: Distance.
        commitment: Kind of commitment it stands for.

    Returns:
        The session.
    """
    return PlannedSession(
        day=_day(offset),
        sport=sport,
        title="Session",
        purpose="Purpose",
        zone=zone,
        duration_minutes=minutes,
        distance_km=km,
        is_key=False,
        commitment=commitment,
        description="Description",
    )


COMMITMENTS = [
    _session(1, Sport.WATER_POLO, zone=3, minutes=75, km=None, commitment=CommitmentKind.PRACTICE),
    _session(3, Sport.WATER_POLO, zone=5, minutes=60, km=None, commitment=CommitmentKind.MATCH),
]
"""The two commitments of the invented week, as the plan must contain them."""


def _checks(
    sessions: list[PlannedSession], constraints: AthleteConstraints | None = None
) -> list[Check]:
    """Check a week made of the commitments and the given sessions.

    Args:
        sessions: Coached sessions.
        constraints: Constraints, the invented ones by default.

    Returns:
        What each violation breaks.
    """
    plan = WeekPlan(week_start=MONDAY, sessions=[*COMMITMENTS, *sessions], rationale="Intent")
    violations = check_week(plan, constraints or _constraints(), RULES, SPIKE, [EARLIER_LONG_RUN])
    return [v.check for v in violations]


def test_a_sound_week_passes() -> None:
    """Commitments kept, time respected, two hard sessions, no hard run after the match."""
    sessions = [_session(0, zone=4), _session(2), _session(6, km=21, minutes=90)]

    assert _checks(sessions) == []


def test_a_missing_commitment_is_flagged() -> None:
    """A week without the Tuesday practice breaks the commitments."""
    plan = WeekPlan(week_start=MONDAY, sessions=[COMMITMENTS[1]], rationale="Intent")

    (violation,) = check_week(plan, _constraints(), RULES, SPIKE, [])

    assert (violation.check, violation.day) == (Check.COMMITMENTS, _day(1))


def test_more_time_than_available_is_flagged() -> None:
    """Coached sessions over the day's minutes break the availability."""
    assert _checks([_session(0, minutes=60), _session(0, minutes=45)]) == [Check.AVAILABILITY]


def test_a_fourth_hard_session_is_flagged() -> None:
    """Practice at zone 3, the match and two hard runs make four hard sessions."""
    assert _checks([_session(0, zone=4), _session(6, zone=3)]) == [Check.HARD_SESSIONS]


@pytest.mark.parametrize(
    ("match_start", "offset", "flagged"),
    [
        ("20:00", 4, True),
        ("08:00", 4, True),
        ("08:00", 5, False),
        (None, 4, True),
        ("20:00", 3, True),
    ],
)
def test_a_hard_run_too_soon_after_a_match_is_flagged(
    match_start: str | None, offset: int, flagged: bool
) -> None:
    """A hard run on the match day or before the 24 h after its end are over is flagged."""
    checks = _checks([_session(offset, zone=4)], _constraints(match_start))

    assert (Check.MATCH_RECOVERY in checks) is flagged


def test_an_easy_run_after_a_match_passes() -> None:
    """The delay only concerns hard runs."""
    assert _checks([_session(4, zone=2)]) == []


def test_a_run_much_longer_than_recent_ones_is_flagged() -> None:
    """A run over 1.10 times the longest run of the 30 days before is flagged."""
    assert _checks([_session(6, km=23, minutes=90)]) == [Check.RUN_SPIKE]


def test_runs_planned_earlier_in_the_week_count_as_reference() -> None:
    """A Saturday run sets the reference of the Sunday run."""
    sessions = [_session(5, km=22, minutes=90), _session(6, km=25, minutes=90)]

    assert _checks(sessions) == [Check.RUN_SPIKE]
