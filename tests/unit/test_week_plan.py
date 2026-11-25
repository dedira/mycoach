"""Unit tests for the planned week and its storage."""

import datetime as dt
from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.errors import ConfigurationError
from mycoach.facts import Sport
from mycoach.plan_store import PLANS_DIR, LocalPlanStore, PlanAuthor
from mycoach.week_plan import PlannedSession, WeekPlan, week_start_of

MONDAY = dt.date(2030, 1, 7)
"""Monday of the invented week."""

STORED_AT = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented plans are stored."""


def _session(
    day: dt.date, sport: Sport = Sport.ROAD_CYCLING, km: float | None = None
) -> PlannedSession:
    """Build a planned session.

    Args:
        day: Its day.
        sport: Its sport.
        km: Its distance.

    Returns:
        The session.
    """
    return PlannedSession(
        day=day,
        sport=sport,
        title="Ride",
        purpose="Endurance",
        zone=2,
        duration_minutes=60,
        distance_km=km,
        is_key=False,
        commitment=None,
        description="Easy ride",
    )


def test_a_run_needs_a_distance() -> None:
    """A run without distance cannot be checked, so it is refused."""
    with pytest.raises(ValidationError):
        _session(MONDAY, Sport.RUNNING)


@pytest.mark.parametrize("start", [MONDAY + dt.timedelta(days=1), MONDAY])
def test_a_week_starts_on_monday_and_holds_its_sessions(start: dt.date) -> None:
    """A week not starting on Monday, or a session outside it, is refused."""
    outside = MONDAY + dt.timedelta(days=7)
    with pytest.raises(ValidationError):
        WeekPlan(week_start=start, sessions=[_session(outside)], rationale="Intent")


def test_week_start_is_the_monday_on_or_before() -> None:
    """Any day of the week gives its Monday."""
    assert {week_start_of(MONDAY + dt.timedelta(days=n)) for n in range(7)} == {MONDAY}


def test_versions_are_appended_never_overwritten(tmp_path: Path) -> None:
    """Each new plan of a week is one more version, the latest read back."""
    store = LocalPlanStore(tmp_path)
    first = WeekPlan(week_start=MONDAY, sessions=[_session(MONDAY)], rationale="First")
    second = WeekPlan(week_start=MONDAY, sessions=[], rationale="Second")

    store.add(first, PlanAuthor.COACH, STORED_AT)
    store.add(second, PlanAuthor.ATHLETE, STORED_AT)

    assert [v.version for v in store.versions(MONDAY)] == [1, 2]
    latest = store.latest(MONDAY)
    assert latest is not None
    assert (latest.plan, latest.author) == (second, PlanAuthor.ATHLETE)
    assert store.latest(MONDAY + dt.timedelta(days=7)) is None


def test_a_broken_stored_line_is_a_configuration_error(tmp_path: Path) -> None:
    """A stored plan that does not match stops the command with its line."""
    (tmp_path / PLANS_DIR).mkdir()
    (tmp_path / PLANS_DIR / f"{MONDAY.isoformat()}.jsonl").write_text("{}\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="line 1"):
        LocalPlanStore(tmp_path).versions(MONDAY)
