"""Unit tests of the Profile section: the usual running volume and what it says unread."""

import datetime as dt

from mycoach.activities import Activity, SportFamily
from mycoach.athlete_sports import AthleteSports
from mycoach.planning_rules import PlanningRules
from mycoach.profile_reading import StoredFile
from mycoach.profile_sports import profile_section, usual_running_km
from mycoach.profile_value import ProfileValue
from tests.fixtures.planning_scenario import REPOSITORY

RULES = PlanningRules.load(REPOSITORY / "knowledge" / "rules")
"""The planning rules of the repository, for the weeks looked back on."""

GOAL = {"sport": "trail_running", "role": "goal", "level": "intermediate"}
"""An invented goal sport."""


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
