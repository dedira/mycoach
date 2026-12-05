"""Plan the rest of the current week again after the athlete saves what shapes the plan.

A profile section the plan is built from (sport roles, performance references, goals,
constraints, health) changes what every day left should hold, so its save always asks
for a replanning, unlike a departure, which asks for one only when it is new. A week
without a plan, or with no day left to plan, is never planned again by itself.

Reading the week is a side effect of the save, never a condition of it: when it fails,
the failure is logged and no replanning is asked for, and the save stands.
"""

import datetime as dt
import logging
from collections.abc import Callable

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.week_inputs import Week, WeekInputs, week_start
from mycoach.errors import MyCoachError
from mycoach.plan_store import LocalPlanStore
from mycoach.week_plan import week_days

LOGGER = logging.getLogger(__name__)


def replan_when_planned[ResultT](
    change: Callable[[], ResultT], start_replan: Callable[[], object]
) -> ResultT:
    """Make a change, then ask for a replanning when the week has a plan and days left.

    Args:
        change: The change, run once.
        start_replan: Asks for the replanning, or joins the one already waiting.

    Returns:
        What the change returned.
    """
    result = change()
    try:
        is_planned = _has_days_to_plan()
    except MyCoachError:
        LOGGER.exception("The current week could not be read after a profile save")
        return result
    if not is_planned:
        return result
    try:
        start_replan()
    except MyCoachError:
        LOGGER.exception("The replanning asked for after a profile save could not be queued")
        return result
    LOGGER.info("Week to be planned again by itself after a profile save")
    return result


def _has_days_to_plan() -> bool:
    """Tell whether the current week has a plan and a day left to plan.

    The plan is looked up first, so a week without one reads nothing else.

    Returns:
        True when a replanning of the rest of the week can store a version.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    store = LocalPlanStore(data_directory(), write_lock())
    monday = week_start(Week.CURRENT, dt.datetime.now().astimezone().date())
    if store.latest(monday) is None:
        return False
    inputs = WeekInputs(Week.CURRENT)
    return inputs.plans_from <= week_days(inputs.week_start)[-1]
