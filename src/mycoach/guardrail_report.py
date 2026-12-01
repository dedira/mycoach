"""What the guardrails say of a planned week, and what they read from before it.

A violation rejects a plan, a notice is shown without rejecting it. Each one names the
rule or constraint it concerns, with the numbers, so the planner can repair the plan and
the athlete can see why.
"""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, NonNegativeInt

from mycoach.run_spikes import DatedRun

WEEK_LABEL = "Week"
"""Names a finding about the whole week, where a weekday would be."""


class Check(StrEnum):
    """What a finding concerns: a rule file or the athlete's constraints."""

    COMMITMENTS = "constraints/commitments"
    AVAILABILITY = "constraints/availability"
    HARD_SESSIONS = "rules/hard-session-cap"
    MATCH_RECOVERY = "rules/water-polo-match-recovery"
    RUN_SPIKE = "rules/running-session-spike"
    WEEKLY_VOLUME = "rules/weekly-running-volume"
    REST_DAYS = "rules/rest-days"
    STRENGTH = "rules/injury-prevention-strength"
    PLAN_SHAPE = "plan/shape"


class Finding(BaseModel):
    """One way a plan breaks, or comes close to, a rule or a constraint.

    Attributes:
        check: What it concerns.
        day: Day concerned, None for the whole week.
        reason: Why, with the numbers involved.
    """

    model_config = ConfigDict(frozen=True)

    check: Check
    day: dt.date | None
    reason: str


class GuardrailReport(BaseModel):
    """The result of checking a plan.

    Attributes:
        violations: What rejects the plan.
        notices: What is shown without rejecting it.
    """

    model_config = ConfigDict(frozen=True)

    violations: list[Finding]
    notices: list[Finding]

    @property
    def passes(self) -> bool:
        """Tell whether the plan passes every rule.

        Returns:
            True without any violation.
        """
        return not self.violations


class History(BaseModel):
    """What happened, is planned or was said, for windows that reach beyond the week.

    Attributes:
        hard_days: Day of each hard session, done or planned, in the days before.
        unrated_sessions: Sessions of those days whose effort is unknown, not counted.
        runs: Runs, done or planned, in the days before.
        data_since: Day of the first recorded activity, None without any: the weekly
            mean only covers the days the history covers.
        unavailable_days: Days the athlete said they cannot train.
    """

    model_config = ConfigDict(frozen=True)

    hard_days: list[dt.date]
    unrated_sessions: NonNegativeInt
    runs: list[DatedRun]
    data_since: dt.date | None
    unavailable_days: list[dt.date]


def when(finding: Finding) -> str:
    """Name the day of a finding.

    Args:
        finding: A finding.

    Returns:
        Its weekday, or `WEEK_LABEL` for a finding about the whole week.
    """
    return WEEK_LABEL if finding.day is None else f"{finding.day:%A}"
