"""Guardrails on running: each run against the recent longest, the week against its mean.

Runs of the days before the week count, done or planned, so a long run is never compared
with an empty history, and a gap in the data is never averaged in as no running.
"""

import datetime as dt
import math
from collections.abc import Sequence

from mycoach.activities import SportFamily
from mycoach.days import DAYS_IN_WEEK
from mycoach.guardrail_report import Check, Finding, GuardrailReport, History
from mycoach.planning_rules import PlanningRules
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun, check_runs
from mycoach.week_plan import WeekPlan

TENTHS = 10
"""Tenths in a kilometre, to round the weekly cap down to a tenth."""


def run_spikes(plan: WeekPlan, spike: RunningSessionSpike, history: History) -> GuardrailReport:
    """Check planned runs against the longest run of the days before each.

    Args:
        plan: The week.
        spike: The run spike rule.
        history: Runs of the days before the week.

    Returns:
        A violation per planned run over the ratio, a notice per run without reference.
    """
    planned = [
        DatedRun(day=s.day, distance_km=s.distance_km, label=s.title)
        for s in plan.sessions
        if FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING and s.distance_km is not None
    ]
    violations: list[Finding] = []
    notices: list[Finding] = []
    for result in check_runs(history.runs, planned, spike):
        run = result.run
        if result.previous_longest_km is None:
            reason = (
                f"{run.label}: {run.distance_km:.1f} km, no run in the {spike.lookback_days} "
                "days before to compare with"
            )
            notices.append(Finding(check=Check.RUN_SPIKE, day=run.day, reason=reason))
        elif result.is_spike:
            reason = (
                f"{run.label}: {run.distance_km:.1f} km, over {spike.distance_ratio} times the "
                f"longest run of the {spike.lookback_days} days before "
                f"({result.previous_longest_km:.1f} km)"
            )
            violations.append(
                Finding(check=Check.RUN_SPIKE, day=run.day, reason=reason, subject=run.label)
            )
    return GuardrailReport(violations=violations, notices=notices)


def running_distance(plan: WeekPlan) -> float:
    """Sum the running distance planned in the week, trail included.

    Args:
        plan: The week.

    Returns:
        Kilometres.
    """
    return sum(
        s.distance_km or 0.0
        for s in plan.sessions
        if FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING
    )


def weekly_baseline_km(
    week_start: dt.date, rules: PlanningRules, runs: Sequence[DatedRun], data_since: dt.date | None
) -> float | None:
    """Average the weekly running distance of the weeks before, on the days covered.

    Args:
        week_start: Monday of the planned week.
        rules: The planning rules, for the number of weeks.
        runs: Runs done or planned before the week.
        data_since: Day of the first recorded activity, None without any.

    Returns:
        Kilometres per week over the days the history covers, None when it covers less
        than a week: a gap in the data is never averaged in as no running.
    """
    window_start = week_start - dt.timedelta(weeks=rules.weekly_volume.baseline_weeks)
    if data_since is None:
        return None
    covered_from = max(window_start, data_since)
    covered_days = (week_start - covered_from).days
    if covered_days < DAYS_IN_WEEK:
        return None
    total = sum(r.distance_km for r in runs if covered_from <= r.day < week_start)
    return total * DAYS_IN_WEEK / covered_days


def weekly_cap_km(baseline: float | None, rules: PlanningRules) -> float:
    """Find the running distance allowed in the week, the same for the model and the check.

    Args:
        baseline: Weekly mean of the weeks before, None without a week of history.
        rules: The planning rules.

    Returns:
        Kilometres, rounded down to a tenth; 0 without a week of history.
    """
    if baseline is None:
        return 0.0
    return math.floor(rules.weekly_volume.max_ratio * baseline * TENTHS) / TENTHS


def weekly_volume(plan: WeekPlan, rules: PlanningRules, history: History) -> GuardrailReport:
    """Cap the running distance of the week against the recent weekly mean.

    Args:
        plan: The week.
        rules: The planning rules.
        history: Runs of the weeks before, how far the history goes, and the running
            already done in the week.

    Returns:
        A violation over the cap, including any running without a week of history,
        and a notice for running commitments, whose distance is not known, those
        still to come today included.
    """
    notices = [
        Finding(
            check=Check.WEEKLY_VOLUME,
            day=c.day,
            reason=f"{c.name} is running without a known distance, not counted in the week",
        )
        for c in plan.commitments
        if FACT_SPORT_FAMILIES[c.sport] is SportFamily.RUNNING
    ]
    so_far = history.week_so_far
    if so_far is not None:
        notices.extend(
            Finding(
                check=Check.WEEKLY_VOLUME,
                day=so_far.plans_from - dt.timedelta(days=1),
                reason=f"{name} is running without a known distance, not counted in the week",
            )
            for name in so_far.running_commitments_today
        )
    if so_far is not None and so_far.runs_without_distance:
        notices.append(
            Finding(
                check=Check.WEEKLY_VOLUME,
                day=None,
                reason=(
                    "runs done this week without a known distance, not counted in the week: "
                    f"{so_far.runs_without_distance}"
                ),
            )
        )
    done = 0.0 if so_far is None else so_far.running_km
    planned = done + running_distance(plan)
    baseline = weekly_baseline_km(plan.week_start, rules, history.runs, history.data_since)
    cap = weekly_cap_km(baseline, rules)
    if planned <= cap:
        return GuardrailReport(violations=[], notices=notices)
    volume = rules.weekly_volume
    if baseline is None:
        reason = (
            f"{planned:.1f} km of running planned, but the activity history covers less than "
            "a week: no running until runs are recorded"
        )
    elif not baseline:
        reason = (
            f"{planned:.1f} km of running planned, but no run in the weeks before: no running "
            "until runs are recorded"
        )
    else:
        reason = (
            f"{planned:.1f} km of running planned, at most {cap:.1f} km: {volume.max_ratio} "
            f"times the weekly mean of the weeks before ({baseline:.1f} km)"
        )
    violation = Finding(check=Check.WEEKLY_VOLUME, day=None, reason=reason)
    return GuardrailReport(violations=[violation], notices=notices)
