"""The Profile section of the profile page: the sports practised and the running volume.

The sports come from the sports file the section writes. The running volume is never
typed: it is the weekly mean of the runs recorded over the weeks the planner looks back
on, the baseline the planner caps the current week with, and it is missing until a week
of history is recorded. Activities that cannot be read leave it unreadable, and the
other values of the page still show.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import Activity
from mycoach.athlete_sports import AthleteSports, SportProfile
from mycoach.planning_rules import PlanningRules
from mycoach.profile_reading import SectionReading, StoredFile, missing_values, unreadable_names
from mycoach.profile_value import ProfileValue
from mycoach.recorded_runs import history_start, recorded_runs
from mycoach.running_guardrails import weekly_baseline_km
from mycoach.week_plan import week_start_of


class ProfileSection(SectionReading):
    """Who the athlete is as an athlete.

    Attributes:
        sports: Each sport said with its role, and a level for a goal sport; none when
            not saved or unreadable.
        running_volume_km: Usual running distance per week, computed from the runs
            recorded; None without a week of recorded history, or when the activities
            cannot be read.
    """

    sports: list[SportProfile]
    running_volume_km: float | None


def profile_section(
    sports: StoredFile[AthleteSports],
    running_volume_km: float | None,
    is_volume_unreadable: bool,
) -> ProfileSection:
    """Build the Profile section.

    Args:
        sports: The sports file.
        running_volume_km: The usual running distance per week, None when unknown.
        is_volume_unreadable: True when the recorded activities cannot be read.

    Returns:
        The section.
    """
    listed = [] if sports.content is None else sports.content.sports
    written: dict[ProfileValue, object | None] = {}
    if not sports.is_unreadable:
        written[ProfileValue.SPORTS] = listed or None
    if not is_volume_unreadable:
        written[ProfileValue.RUNNING_VOLUME] = running_volume_km
    return ProfileSection(
        sports=listed,
        running_volume_km=running_volume_km,
        missing=missing_values(written),
        unreadable_values=[ProfileValue.RUNNING_VOLUME] if is_volume_unreadable else [],
        unreadable_files=unreadable_names(sports),
    )


def usual_running_km(
    activities: Sequence[Activity], today: dt.date, rules: PlanningRules
) -> float | None:
    """Compute the usual running distance per week, as the planner reads it for this week.

    Args:
        activities: Every recorded activity.
        today: The athlete's current date.
        rules: The planning rules, for the weeks looked back on.

    Returns:
        Kilometres per week, rounded to a tenth; None without a week of recorded history.
    """
    monday = week_start_of(today)
    runs = recorded_runs(activities, until=monday - dt.timedelta(days=1))
    baseline = weekly_baseline_km(monday, rules, runs, history_start(activities, today))
    return None if baseline is None else round(baseline, 1)
