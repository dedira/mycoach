"""What the guardrails say of a planned week, and what they read from before it.

A violation rejects a plan, a notice is shown without rejecting it. Each one names the
rule or constraint it concerns, with the numbers, so the planner can repair the plan and
the athlete can see why.
"""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, NonNegativeFloat, NonNegativeInt

from mycoach.run_spikes import DatedRun

WEEK_LABEL = "Week"
"""Names a finding about the whole week, where a weekday would be."""


class Check(StrEnum):
    """What a finding concerns: a rule file or the athlete's constraints."""

    COMMITMENTS = "constraints/commitments"
    AVAILABILITY = "constraints/availability"
    SPORTS = "constraints/sports"
    HARD_SESSIONS = "rules/hard-session-cap"
    MATCH_RECOVERY = "rules/water-polo-match-recovery"
    RUN_SPIKE = "rules/running-session-spike"
    WEEKLY_VOLUME = "rules/weekly-running-volume"
    REST_DAYS = "rules/rest-days"
    STRENGTH = "rules/injury-prevention-strength"
    CONSERVATIVE_MODE = "rules/conservative-mode"
    WEEK_AXIS = "rules/week-axis-sessions"
    PLAN_SHAPE = "plan/shape"


class Finding(BaseModel):
    """One way a plan breaks, or comes close to, a rule or a constraint.

    Attributes:
        check: What it concerns.
        day: Day concerned, None for the whole week.
        reason: Why, with the numbers involved.
        subject: The session or commitment concerned, by its name and without figures,
            so two findings of one check on one day stay apart; None when the finding
            concerns the day or the week as a whole.
    """

    model_config = ConfigDict(frozen=True)

    check: Check
    day: dt.date | None
    reason: str
    subject: str | None = None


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


class WeekSoFar(BaseModel):
    """What was done in a week before the days a new version of it plans.

    Those days are past: what was done on them counts, not what was planned.

    Attributes:
        plans_from: First day the new version plans.
        active_days: Days of the week before it with a session done or reported.
        running_km: Running distance done in the week before it, trail included, with
            the runs still planned today once a session is done today.
        running_km_planned_today: The part of that distance still planned today, not
            done yet.
        runs_without_distance: Runs done before it whose distance is unknown, not
            counted in the running distance.
        running_commitments_today: Names of the running commitments still to come
            today, whose distance is unknown.
        strength_sessions: Strength or mobility sessions done in the week before it.
    """

    model_config = ConfigDict(frozen=True)

    plans_from: dt.date
    active_days: list[dt.date]
    running_km: NonNegativeFloat
    running_km_planned_today: NonNegativeFloat
    runs_without_distance: NonNegativeInt
    running_commitments_today: list[str]
    strength_sessions: NonNegativeInt


class History(BaseModel):
    """What happened, is planned or was said, for windows that reach beyond the week.

    Attributes:
        hard_days: Day of each hard session, done or planned, in the days before the
            first day planned, the days of the week already past included.
        unrated_sessions: Sessions of those days whose effort is unknown, not counted.
        runs: Runs, done or planned, in the days before, the week's included.
        data_since: Day of the first recorded activity, None without any: the weekly
            mean only covers the days the history covers.
        unavailable_days: Days the athlete said they cannot train.
        week_so_far: What was done in the week before the days planned, None when the
            whole week is planned.
    """

    model_config = ConfigDict(frozen=True)

    hard_days: list[dt.date]
    unrated_sessions: NonNegativeInt
    runs: list[DatedRun]
    data_since: dt.date | None
    unavailable_days: list[dt.date]
    week_so_far: WeekSoFar | None

    def plans_from(self, week_start: dt.date) -> dt.date:
        """Find the first day of the week a plan decides.

        Args:
            week_start: Monday of the week.

        Returns:
            The first day not past, or the Monday when the whole week is planned.
        """
        return week_start if self.week_so_far is None else self.week_so_far.plans_from


def when(finding: Finding) -> str:
    """Name the day of a finding.

    Args:
        finding: A finding.

    Returns:
        Its weekday, or `WEEK_LABEL` for a finding about the whole week.
    """
    return WEEK_LABEL if finding.day is None else f"{finding.day:%A}"
