"""Weekly load history operation: the load of each recent week, done and targeted.

The athlete chose on 2026-12-02 what the chart on top of the daily view shows: twelve
calendar weeks before the current one and the current one, each set against the target
of the latest version of its plan.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import data_directory, rules_directory, write_lock
from mycoach.application.training import every_session
from mycoach.days import DAYS_IN_WEEK
from mycoach.plan_store import LocalPlanStore
from mycoach.planning_rules import PlanningRules
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import week_start_of
from mycoach.weekly_load import PlanVersion, WeekLoad, weekly_loads

WEEKS_BEFORE = 12
"""Calendar weeks shown before the current one: three months of a race build."""


class WeeklyLoadHistory(BaseModel):
    """The load of each recent week, oldest first, the current one last.

    Attributes:
        weeks: Each week's load, done and targeted.
    """

    model_config = ConfigDict(frozen=True)

    weeks: list[WeekLoad]


def weekly_load_history() -> WeeklyLoadHistory:
    """Read the load of the recent weeks and the targets of their plans.

    Returns:
        The weeks, oldest first.

    Raises:
        MyCoachError: A stored file, the rules or the profile cannot be read.
    """
    today = dt.datetime.now().astimezone().date()
    current = week_start_of(today)
    mondays = [
        current - dt.timedelta(days=DAYS_IN_WEEK * before) for before in range(WEEKS_BEFORE, -1, -1)
    ]
    store = LocalPlanStore(data_directory(), write_lock())

    def plan_of(monday: dt.date) -> PlanVersion | None:
        """Read the latest version of a week's plan.

        Args:
            monday: The week's Monday.

        Returns:
            The version and its plan, None without one.
        """
        stored = store.latest(monday)
        return None if stored is None else PlanVersion(version=stored.version, plan=stored.plan)

    rules_dir = rules_directory()
    weeks = weekly_loads(
        mondays,
        today,
        every_session(),
        plan_of,
        PlanningRules.load(rules_dir),
        RpeCategoryAnchors.load(rules_dir),
    )
    return WeeklyLoadHistory(weeks=weeks)
