"""Unit tests for the sports of the Profile section: what is refused, and what the planner reads."""

import datetime as dt
from typing import Any

import pytest
from pydantic import ValidationError

from mycoach.activities import Activity, SportFamily
from mycoach.athlete_sports import AthleteSports, SportsEdit, sports_of
from mycoach.planning_context import PlanningContext
from mycoach.planning_rules import PlanningRules
from mycoach.profile_reading import StoredFile
from mycoach.profile_sports import profile_section, usual_running_km
from mycoach.profile_value import ProfileValue
from tests.fixtures.planning_scenario import REPOSITORY

RULES = PlanningRules.load(REPOSITORY / "knowledge" / "rules")
"""The planning rules of the repository."""

GOAL = {"sport": "trail_running", "role": "goal", "level": "intermediate"}
"""An invented goal sport."""

CROSS = {"sport": "road_cycling", "role": "cross_training", "level": None}
"""An invented cross-training sport."""


def test_the_file_lists_the_sports_in_the_order_of_the_coach() -> None:
    """Whatever the order of the section, the file lists the sports as the coach orders them."""
    written = sports_of(SportsEdit.model_validate({"sports": [CROSS, GOAL]}))

    assert [entry.sport.value for entry in written.sports] == ["trail_running", "road_cycling"]
    assert written.schema_version == 1


@pytest.mark.parametrize(
    ("sports", "named"),
    [
        ([{**GOAL, "level": None}], "a goal sport needs a level"),
        ([{**CROSS, "level": "advanced"}], "only a goal sport has a level"),
        ([GOAL, {**GOAL, "role": "social", "level": None}], "listed twice"),
    ],
)
def test_sports_that_cannot_be_true_are_refused(sports: list[dict[str, Any]], named: str) -> None:
    """A goal without a level, a level on another role, or a sport twice is refused."""
    with pytest.raises(ValidationError, match=named):
        SportsEdit.model_validate({"sports": sports})


def test_the_planner_reads_the_sports_only_when_said() -> None:
    """A context without sports leaves the key out; one with sports gives each."""
    without = PlanningContext.model_construct(sports=None)
    sports = AthleteSports.model_validate({"schema_version": 1, "sports": [GOAL]})
    said = PlanningContext.model_construct(sports=sports.sports)

    assert "sports" not in without.model_dump(include={"sports"})
    assert said.model_dump(include={"sports"})["sports"][0]["level"] == "intermediate"


def _run(day: dt.date, km: float) -> Activity:
    """Build a recorded run.

    Args:
        day: Its day.
        km: Its distance.

    Returns:
        The activity.
    """
    return Activity(
        source="test",
        source_id=f"run-{day}",
        name=None,
        sport=SportFamily.RUNNING.value,
        sport_family=SportFamily.RUNNING,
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


TODAY = dt.date(2030, 1, 16)
"""An invented Wednesday."""


def test_the_running_volume_is_the_weekly_mean_of_the_weeks_before() -> None:
    """A run of 20 km on each of the four Mondays before, one this week left out: 20 km a week."""
    monday = TODAY - dt.timedelta(days=2)
    runs = [_run(monday - dt.timedelta(days=7 * week), 20) for week in range(1, 5)]

    assert usual_running_km([*runs, _run(TODAY, 30)], TODAY, RULES) == 20.0


def test_the_running_volume_is_unknown_without_a_week_of_history() -> None:
    """Runs recorded only since this week give no usual volume."""
    assert usual_running_km([_run(TODAY, 10)], TODAY, RULES) is None


def test_activities_that_cannot_be_read_leave_the_volume_unreadable() -> None:
    """The running volume is said unreadable, not missing, and the sports still show."""
    sports = AthleteSports.model_validate({"schema_version": 1, "sports": [GOAL]})
    stored = StoredFile[AthleteSports](name="sports.json", content=sports, is_unreadable=False)

    section = profile_section(stored, None, is_volume_unreadable=True)

    assert section.unreadable_values == [ProfileValue.RUNNING_VOLUME]
    assert section.missing == []
    assert section.sports == sports.sports
