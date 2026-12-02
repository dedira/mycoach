"""Restore the previous version of a week, as the athlete's own decision.

The version before the current one comes back for the days to come; the days past stay
as they are, and the commitments are the ones declared now. It is checked by the
guardrails like any version: one that breaks a rule now is refused with the reasons,
since a rule is never bypassed. A restored version is stored with the athlete as
author, and restoring again brings back the one it replaced.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import data_directory, write_lock
from mycoach.application.week_inputs import CheckedPlan, Week, WeekInputs
from mycoach.errors import NoEarlierVersionError
from mycoach.guardrail_report import GuardrailReport
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.replanning import changed_days, restored
from mycoach.week_plan import commitments_on, week_days


class RestoredWeek(BaseModel):
    """The outcome of restoring the previous version of a week.

    Attributes:
        restored_version: The version brought back.
        checked: The new version stored and its report, None when it was refused.
        changed_days: Days whose sessions differ from the version replaced, empty when
            nothing was stored.
        refused: What the restored version breaks now, None when it was stored.
    """

    model_config = ConfigDict(frozen=True)

    restored_version: int
    checked: CheckedPlan | None
    changed_days: list[dt.date]
    refused: GuardrailReport | None


def restore_previous_version(week: Week) -> RestoredWeek:
    """Bring the version before the current one back, if it passes the guardrails now.

    Args:
        week: Which week.

    Returns:
        The version stored, or what refuses it.

    Raises:
        NoEarlierVersionError: The week has one version at most.
        MyCoachError: A file, a rule or an activity cannot be read.
    """
    lock = write_lock()
    with lock.held():
        inputs = WeekInputs(week)
        store = LocalPlanStore(data_directory(), lock)
        versions = store.versions(inputs.week_start)
        if len(versions) < 2:
            raise NoEarlierVersionError("this week has no earlier version to restore")
        latest, earlier = versions[-1], versions[-2]
        days_to_come = [d for d in week_days(inputs.week_start) if d >= inputs.plans_from]
        plan = restored(
            latest.plan,
            earlier.plan,
            inputs.plans_from,
            commitments_on(inputs.constraints, days_to_come),
        )
        report = inputs.check(plan)
        if not report.passes:
            return RestoredWeek(
                restored_version=earlier.version, checked=None, changed_days=[], refused=report
            )
        stored = store.add(plan, PlanAuthor.ATHLETE, dt.datetime.now().astimezone())
    return RestoredWeek(
        restored_version=earlier.version,
        checked=CheckedPlan(stored=stored, report=report),
        changed_days=changed_days(latest.plan, plan, inputs.plans_from),
        refused=None,
    )
