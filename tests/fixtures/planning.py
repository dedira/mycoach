"""Invented planning inputs shared by the planning tests: never the athlete's data."""

import datetime as dt
from typing import Any

from mycoach.constraints import AthleteConstraints, Slot
from mycoach.days import Weekday
from mycoach.facts import Sport
from mycoach.planning_rules import Zone
from mycoach.week_plan import PlannedSession, WeekPlan, commitments_on, week_days

MONDAY = dt.date(2030, 1, 7)
"""Monday of the invented week."""

PROPOSED_GOAL: dict[str, Any] = {
    "energy_system": "aerobic",
    "sport": None,
    "summary": "Consolider la base aérobie.",
}
"""Goal of an invented proposal, as the model writes it: an aerobic week, general."""

AVAILABLE_MINUTES = 90
"""Minutes available every day of the invented athlete."""


def day_of_week(offset: int) -> dt.date:
    """Find a day of the invented week.

    Args:
        offset: 0 for Monday, negative before the week.

    Returns:
        The day.
    """
    return MONDAY + dt.timedelta(days=offset)


def constraints_document(
    match_offset: int = 3, match_start: str | None = "20:00"
) -> dict[str, Any]:
    """Build invented constraints: a Tuesday practice and one match.

    Args:
        match_offset: Day of the match, 0 for Monday.
        match_start: Start of the match, None when unknown.

    Returns:
        The document, as an athlete would write it.
    """
    return {
        "schema_version": 1,
        "weekly_commitments": [
            {
                "name": "Practice",
                "kind": "practice",
                "sport": "water_polo",
                "weekdays": ["tuesday"],
                "start": "19:00",
                "duration_minutes": 75,
                "intensity": "moderate",
                "skipped_dates": [],
            }
        ],
        "dated_commitments": [
            {
                "name": "Match",
                "kind": "match",
                "sport": "water_polo",
                "date": day_of_week(match_offset).isoformat(),
                "start": match_start,
                "duration_minutes": 60,
                "intensity": None,
            }
        ],
        "availability": {
            w.value: {"minutes": AVAILABLE_MINUTES, "slots": ["morning", "evening"]}
            for w in Weekday
        },
        "facilities": {
            "indoor_trainer": True,
            "treadmill": False,
            "pool": {"weekdays": [], "length_m": None},
            "hills": {"climb_m_per_session": None, "access": None},
        },
        "preferences": {"long_run_weekdays": [], "rest_weekdays": []},
    }


def session(
    offset: int,
    sport: Sport = Sport.RUNNING,
    zone: Zone = 2,
    minutes: int = 45,
    km: float | None = 8,
    slot: Slot = Slot.MORNING,
    title: str = "Session",
) -> PlannedSession:
    """Build a coached session of the invented week.

    Args:
        offset: Day, 0 for Monday.
        sport: Sport.
        zone: Main zone.
        minutes: Duration.
        km: Distance.
        slot: Part of the day.
        title: Short name.

    Returns:
        The session.
    """
    return PlannedSession(
        day=day_of_week(offset),
        slot=slot,
        sport=sport,
        title=title,
        purpose="Purpose",
        zone=zone,
        duration_minutes=minutes,
        distance_km=km,
        is_key=False,
        description="Description",
    )


def week(constraints: AthleteConstraints, sessions: list[PlannedSession]) -> WeekPlan:
    """Build the invented week: the declared commitments and the given sessions.

    Args:
        constraints: The constraints whose commitments are placed.
        sessions: Coached sessions.

    Returns:
        The plan.
    """
    return WeekPlan(
        week_start=MONDAY,
        commitments=commitments_on(constraints, week_days(MONDAY)),
        sessions=sessions,
        rationale="Intent of the week",
    )
