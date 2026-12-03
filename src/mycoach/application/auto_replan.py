"""Plan the rest of the current week again by itself after a change that departs from it.

The deviations of the week are read before and after a change: a message processed, a
fetch, an effort tapped or a memory change accepted. When the change brings one that
was not there before, a replanning is asked for, one at a time. A week without a plan,
or with no day left to plan, has no deviation and is never planned again by itself.
When the coach stores a version between the two reads, as a replanning running
meanwhile does, the two reads compare two plans and say nothing of the change: the
replanning that follows the running one is asked for, so the change is planned with.
When the athlete restored one meanwhile, the restored version is read twice: on the
inputs as they were before the change, then as they are after it. Only a deviation the
change brought to the restored version asks for a replanning, which then stores over the
restore: what the restore brought alone is the athlete's decision and asks for nothing.

Reading the week is a side effect of the change, never a condition of it: when it
fails, the failure is logged and no replanning is asked for, and the change stands.
"""

import datetime as dt
import logging
from collections.abc import Callable
from enum import StrEnum
from functools import partial

from pydantic import BaseModel, ConfigDict, PositiveInt

from mycoach.application.settings import data_directory, rules_directory, write_lock
from mycoach.application.week_inputs import Week, WeekInputs, week_start
from mycoach.errors import MyCoachError, VersionNotFoundError
from mycoach.plan_deviations import Deviation, WeekState, broken_rules, deviations
from mycoach.plan_store import LocalPlanStore, PlanAuthor, StoredPlan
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

    A version the coach stored between the reads before and after the change asks for
    one too: the reads then compare two plans and cannot tell what the change brought. A
    version the athlete restored between them asks for one only when the change brought a
    deviation to it: the restored version is read again on the inputs before the change,
    and what it departs from there is the athlete's decision.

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
    if after is None:
        return result
    is_same_week = before.week_start == after.week_start
    is_plan_changed = before.version is not None and after.version != before.version
    is_restored = is_plan_changed and after.author is PlanAuthor.ATHLETE
    if is_restored and not is_same_week:
        LOGGER.info("Week not planned again: a new week began during the change")
        return result
    restored_version = after.version if is_restored else None
    if restored_version is not None:
        restored = _read_restored(before, restored_version)
        if restored is None:
            return result
        new = after.deviations - restored
        if not new:
            LOGGER.info("Week not planned again: the athlete restored a version during the change")
            return result
        LOGGER.info(
            "Week planned again by itself over a restore, after: %s", sorted(d.detail for d in new)
        )
    elif is_plan_changed:
        LOGGER.info("Week planned again by itself: a version was stored during the change")
    else:
        new = after.deviations - before.deviations
        if not new:
            return result
        LOGGER.info("Week planned again by itself after: %s", sorted(d.detail for d in new))
    try:
        start_replan()
    except MyCoachError:
        LOGGER.exception("The replanning asked for after a change could not be queued")
    return result


class WeekDeviations(BaseModel):
    """How the current week departs from the version read.

    Attributes:
        week_start: Monday of the week read, None without a plan.
        version: The version the deviations are read against, None without a plan.
        author: Who made that version, None without a plan.
        deviations: The deviations, empty without a plan.
        of_version: Reads the deviations of another version of the same week on the
            inputs of this read, such as a version restored since.
    """

    model_config = ConfigDict(frozen=True)

    week_start: dt.date | None
    version: PositiveInt | None
    author: PlanAuthor | None
    deviations: frozenset[Deviation]
    of_version: Callable[[PositiveInt], frozenset[Deviation]]


def _without_plan(version: PositiveInt) -> frozenset[Deviation]:
    """Refuse to read a version of a week read without a plan.

    Args:
        version: The version asked for.

    Raises:
        VersionNotFoundError: Always: the week had no version to read on those inputs.
    """
    raise VersionNotFoundError(f"Version {version} cannot be read: the week had no plan then")


NO_PLAN = WeekDeviations(
    week_start=None, version=None, author=None, deviations=frozenset(), of_version=_without_plan
)
"""What a week without a plan reads."""


def _read(watched: Watched) -> WeekDeviations | None:
    """Read the deviations of the current week.

    Args:
        watched: Which deviations count.

    Returns:
        The deviations and the version read; None when the week cannot be read.
    """
    try:
        return current_deviations(watched)
    except MyCoachError:
        LOGGER.exception("The current week could not be read to watch a change")
        return None


def _read_restored(before: WeekDeviations, version: PositiveInt) -> frozenset[Deviation] | None:
    """Read the version restored during a change on the inputs before the change.

    Args:
        before: The read before the change, of the same week.
        version: The restored version.

    Returns:
        Its deviations without the change; None when they cannot be read.
    """
    try:
        return before.of_version(version)
    except MyCoachError:
        LOGGER.exception("The restored version could not be read to watch a change")
        return None


def current_deviations(watched: Watched) -> WeekDeviations:
    """Read how the current week departs from its latest version.

    The plan is looked up first, so a week without one reads nothing else.

    Args:
        watched: Which deviations count.

    Returns:
        The deviations and the version read, `NO_PLAN` when the week has none.

    Raises:
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    store = LocalPlanStore(data_directory(), write_lock())
    monday = week_start(Week.CURRENT, dt.datetime.now().astimezone().date())
    if store.latest(monday) is None:
        return NO_PLAN
    inputs = WeekInputs(Week.CURRENT)
    stored = store.latest(inputs.week_start)
    if stored is None:
        return NO_PLAN
    return WeekDeviations(
        week_start=inputs.week_start,
        version=stored.version,
        author=stored.author,
        deviations=_deviations_of(stored, inputs, watched),
        of_version=partial(_version_deviations, store, inputs, watched),
    )


def _version_deviations(
    store: LocalPlanStore, inputs: WeekInputs, watched: Watched, version: PositiveInt
) -> frozenset[Deviation]:
    """Read how a version of the week departs from these inputs.

    Args:
        store: The plans.
        inputs: The inputs, as read earlier.
        watched: Which deviations count.
        version: The version.

    Returns:
        Its deviations.

    Raises:
        VersionNotFoundError: The week has no such version.
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    found = [stored for stored in store.versions(inputs.week_start) if stored.version == version]
    if not found:
        raise VersionNotFoundError(f"The week of {inputs.week_start} has no version {version}")
    return _deviations_of(found[0], inputs, watched)


def _deviations_of(
    stored: StoredPlan, inputs: WeekInputs, watched: Watched
) -> frozenset[Deviation]:
    """Read how a version departs from the inputs of its week.

    Args:
        stored: The version.
        inputs: The inputs.
        watched: Which deviations count.

    Returns:
        Its deviations.

    Raises:
        MyCoachError: A rule cannot be read.
    """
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
