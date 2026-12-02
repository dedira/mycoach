"""Plan the rest of the current week again by itself after a change that departs from it.

The deviations of the week are read before and after a change: a message processed, a
fetch, an effort tapped or a memory change accepted. When the change brings one that
was not there before, a replanning is asked for, one at a time. A week without a plan,
or with no day left to plan, has no deviation and is never planned again by itself.

Reading the week is a side effect of the change, never a condition of it: when it
fails, the failure is logged and no replanning is asked for, and the change stands.
"""

import datetime as dt
import logging
from collections.abc import Callable
from enum import StrEnum

from mycoach.application.settings import data_directory, rules_directory, write_lock
from mycoach.application.week_inputs import Week, WeekInputs, week_start
from mycoach.errors import MyCoachError
from mycoach.plan_deviations import Deviation, WeekState, broken_rules, deviations
from mycoach.plan_store import LocalPlanStore
from mycoach.rules import RpeCategoryAnchors

LOGGER = logging.getLogger(__name__)


class Watched(StrEnum):
    """Which deviations a change is watched for."""

    DEPARTURES = "departures"
    """What the athlete did, announced or said against the plan."""

    DEPARTURES_AND_RULES = "departures_and_rules"
    """The same, plus the rules the plan breaks, after a memory change."""


def replan_after[ResultT](
    change: Callable[[], ResultT], start_replan: Callable[[], object], watched: Watched
) -> ResultT:
    """Make a change, then ask for a replanning if it brought a new deviation.

    Args:
        change: The change, run once.
        start_replan: Asks for the replanning, or joins the one already waiting.
        watched: Which deviations count.

    Returns:
        What the change returned.
    """
    before = _read(watched)
    result = change()
    if before is None:
        return result
    after = _read(watched)
    new = frozenset() if after is None else after - before
    if new:
        LOGGER.info("Week planned again by itself after: %s", sorted(d.detail for d in new))
        try:
            start_replan()
        except MyCoachError:
            LOGGER.exception("The replanning asked for after a change could not be queued")
    return result


def _read(watched: Watched) -> frozenset[Deviation] | None:
    """Read the deviations of the current week.

    Args:
        watched: Which deviations count.

    Returns:
        The deviations, empty without a plan; None when the week cannot be read.
    """
    try:
        return current_deviations(watched)
    except MyCoachError:
        LOGGER.exception("The current week could not be read to watch a change")
        return None


def current_deviations(watched: Watched) -> frozenset[Deviation]:
    """Read how the current week departs from its latest version.

    The plan is looked up first, so a week without one reads nothing else.

    Args:
        watched: Which deviations count.

    Returns:
        The deviations, empty when the week has no plan.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    store = LocalPlanStore(data_directory(), write_lock())
    monday = week_start(Week.CURRENT, dt.datetime.now().astimezone().date())
    if store.latest(monday) is None:
        return frozenset()
    inputs = WeekInputs(Week.CURRENT)
    stored = store.latest(inputs.week_start)
    if stored is None:
        return frozenset()
    state = WeekState(
        plan=stored.plan,
        plans_from=inputs.plans_from,
        today=inputs.today,
        sessions=inputs.summary.sessions,
        facts=inputs.facts,
    )
    found = deviations(state, inputs.rules, RpeCategoryAnchors.load(rules_directory()))
    if watched is Watched.DEPARTURES_AND_RULES:
        found |= broken_rules(state, inputs.check(stored.plan))
    return found
