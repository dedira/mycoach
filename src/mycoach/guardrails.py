"""Deterministic checks of a planned week against the athlete's constraints and the rules.

Every plan is checked before it is shown. A check returns the rule it applies and why
the plan breaks it, so the planner can repair the plan and the athlete can see why.
"""

import datetime as dt
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, PositiveFloat

from mycoach.activities import SportFamily
from mycoach.constraints import AthleteConstraints, CommitmentKind
from mycoach.days import WEEKDAY_ORDER
from mycoach.facts import Sport
from mycoach.load import FACT_SPORT_FAMILIES
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.rules import RunningSessionSpike
from mycoach.week_plan import PlannedSession, WeekPlan


class Check(StrEnum):
    """What a violation breaks: a rule file or the athlete's constraints."""

    COMMITMENTS = "constraints/commitments"
    AVAILABILITY = "constraints/availability"
    HARD_SESSIONS = "rules/hard-session-cap"
    MATCH_RECOVERY = "rules/water-polo-match-recovery"
    RUN_SPIKE = "rules/running-session-spike"


class Violation(BaseModel):
    """One way a plan breaks a rule or a constraint.

    Attributes:
        check: What it breaks.
        day: Day concerned.
        reason: Why, with the numbers involved.
    """

    model_config = ConfigDict(frozen=True)

    check: Check
    day: dt.date
    reason: str


class EarlierRun(BaseModel):
    """A run done before the planned week, for the run spike check.

    Attributes:
        day: Its day.
        distance_km: Its distance.
    """

    model_config = ConfigDict(frozen=True)

    day: dt.date
    distance_km: PositiveFloat


class Expected(BaseModel):
    """A fixed commitment the week must contain.

    Attributes:
        day: Its day.
        sport: Its sport.
        kind: Practice, match or other.
        start: Its start, None when not given.
        duration_minutes: Its duration, None when not given.
    """

    model_config = ConfigDict(frozen=True)

    day: dt.date
    sport: Sport
    kind: CommitmentKind
    start: dt.time | None
    duration_minutes: int | None


def expected_commitments(plan: WeekPlan, constraints: AthleteConstraints) -> list[Expected]:
    """List the fixed commitments that fall in the planned week.

    Args:
        plan: The week.
        constraints: The athlete's constraints.

    Returns:
        Weekly commitments on their days, except skipped dates, then dated ones.
    """
    expected = [
        Expected(
            day=day,
            sport=c.sport,
            kind=c.kind,
            start=c.start,
            duration_minutes=c.duration_minutes,
        )
        for c in constraints.weekly_commitments
        for day in plan.days()
        if WEEKDAY_ORDER[day.weekday()] in c.weekdays and day not in c.skipped_dates
    ]
    expected.extend(
        Expected(
            day=c.date,
            sport=c.sport,
            kind=c.kind,
            start=c.start,
            duration_minutes=c.duration_minutes,
        )
        for c in constraints.dated_commitments
        if c.date in plan.days()
    )
    return expected


def check_week(
    plan: WeekPlan,
    constraints: AthleteConstraints,
    rules: PlanningRules,
    spike: RunningSessionSpike,
    earlier_runs: Sequence[EarlierRun],
) -> list[Violation]:
    """Check a planned week against the athlete's constraints and the coaching rules.

    Args:
        plan: The week.
        constraints: The athlete's constraints.
        rules: The planning rules.
        spike: The run spike rule.
        earlier_runs: Runs done before the week, at least over the spike look-back.

    Returns:
        Every violation, by day; none when the plan passes.
    """
    expected = expected_commitments(plan, constraints)
    violations = [
        *_missing_commitments(plan, expected),
        *_over_availability(plan, constraints),
        *_too_many_hard_sessions(plan, rules),
        *_runs_after_matches(plan, expected, rules),
        *_run_spikes(plan, spike, earlier_runs),
    ]
    return sorted(violations, key=lambda v: (v.day, v.check))


def _missing_commitments(plan: WeekPlan, expected: Sequence[Expected]) -> list[Violation]:
    """Find fixed commitments the week leaves out.

    Args:
        plan: The week.
        expected: Commitments of the week.

    Returns:
        One violation per commitment without a matching session.
    """
    return [
        Violation(
            check=Check.COMMITMENTS,
            day=e.day,
            reason=f"the {e.sport} {e.kind} of this day is missing",
        )
        for e in expected
        if not any(
            s.day == e.day and s.sport is e.sport and s.commitment is e.kind for s in plan.sessions
        )
    ]


def _over_availability(plan: WeekPlan, constraints: AthleteConstraints) -> list[Violation]:
    """Find days whose coached sessions exceed the time the athlete has.

    Args:
        plan: The week.
        constraints: The athlete's constraints.

    Returns:
        One violation per day over its available minutes, or without known minutes.
    """
    violations: list[Violation] = []
    for day in plan.days():
        coached = [s for s in plan.sessions if s.day == day and s.commitment is None]
        if not coached:
            continue
        available = constraints.availability.of(WEEKDAY_ORDER[day.weekday()]).minutes
        planned = sum(s.duration_minutes for s in coached)
        if available is None:
            reason = f"{planned} min planned, but the available time of this day is unknown"
        elif planned > available:
            reason = f"{planned} min planned for {available} min available"
        else:
            continue
        violations.append(Violation(check=Check.AVAILABILITY, day=day, reason=reason))
    return violations


def _is_hard(session: PlannedSession, rules: PlanningRules) -> bool:
    """Tell whether a session counts as hard: from the cap's band up, or any match.

    Args:
        session: A planned session.
        rules: The planning rules.

    Returns:
        True for a hard session. A match is assumed hard for planning, as its card says.
    """
    band = rules.zone_bands.band(session.zone)
    return session.commitment is CommitmentKind.MATCH or at_least(
        band, rules.hard_cap.hard_from_band
    )


def _too_many_hard_sessions(plan: WeekPlan, rules: PlanningRules) -> list[Violation]:
    """Find the hard sessions beyond the cap of the window.

    Args:
        plan: The week.
        rules: The planning rules.

    Returns:
        One violation on the day of the first hard session over the cap.
    """
    cap = rules.hard_cap
    hard = sorted((s for s in plan.sessions if _is_hard(s, rules)), key=lambda s: s.day)
    for index, session in enumerate(hard):
        start = session.day - dt.timedelta(days=cap.window_days - 1)
        in_window = [s for s in hard[: index + 1] if s.day >= start]
        if len(in_window) > cap.max_hard_sessions:
            return [
                Violation(
                    check=Check.HARD_SESSIONS,
                    day=session.day,
                    reason=(
                        f"{len(in_window)} hard sessions in {cap.window_days} days, "
                        f"at most {cap.max_hard_sessions}"
                    ),
                )
            ]
    return []


def _match_end(match: Expected) -> dt.datetime:
    """Find when a match ends, as late as its day allows when its time is not known.

    Args:
        match: The match.

    Returns:
        Its end: start plus duration, else the end of its day.
    """
    if match.start is None or match.duration_minutes is None:
        return dt.datetime.combine(match.day, dt.time.max)
    start = dt.datetime.combine(match.day, match.start)
    return start + dt.timedelta(minutes=match.duration_minutes)


def _runs_after_matches(
    plan: WeekPlan, expected: Sequence[Expected], rules: PlanningRules
) -> list[Violation]:
    """Find hard runs planned too soon after a water-polo match.

    A planned run has a day, not a time: it is flagged when its day starts before the
    end of the recovery delay, so on the match day and, for 24 hours, on the next day.

    Args:
        plan: The week.
        expected: Commitments of the week.
        rules: The planning rules.

    Returns:
        One violation per hard run inside a recovery delay.
    """
    recovery = rules.match_recovery
    matches = [
        e for e in expected if e.kind is CommitmentKind.MATCH and e.sport is Sport.WATER_POLO
    ]
    violations: list[Violation] = []
    for match in matches:
        until = _match_end(match) + dt.timedelta(hours=recovery.hours_after_match)
        for session in plan.sessions:
            is_run = FACT_SPORT_FAMILIES[session.sport] is SportFamily.RUNNING
            band = rules.zone_bands.band(session.zone)
            is_hard_run = is_run and at_least(band, recovery.hard_running_from_band)
            too_soon = (
                match.day <= session.day and dt.datetime.combine(session.day, dt.time.min) < until
            )
            if is_hard_run and too_soon:
                violations.append(
                    Violation(
                        check=Check.MATCH_RECOVERY,
                        day=session.day,
                        reason=(
                            f"hard run less than {recovery.hours_after_match} h after the "
                            f"water-polo match of {match.day}"
                        ),
                    )
                )
    return violations


def _run_spikes(
    plan: WeekPlan, spike: RunningSessionSpike, earlier_runs: Sequence[EarlierRun]
) -> list[Violation]:
    """Find planned runs much longer than the longest run of the days before.

    Runs done before the week and runs planned earlier in the week are both counted.

    Args:
        plan: The week.
        spike: The run spike rule.
        earlier_runs: Runs done before the week.

    Returns:
        One violation per planned run over the ratio; a run without any earlier run in
        its look-back window has no reference and is not flagged.
    """
    planned = [
        EarlierRun(day=s.day, distance_km=s.distance_km)
        for s in plan.sessions
        if FACT_SPORT_FAMILIES[s.sport] is SportFamily.RUNNING
        and s.sport is not Sport.HIKING
        and s.distance_km is not None
    ]
    runs = [*earlier_runs, *planned]
    violations: list[Violation] = []
    for run in planned:
        start = run.day - dt.timedelta(days=spike.lookback_days)
        earlier = [r.distance_km for r in runs if start <= r.day < run.day]
        if not earlier:
            continue
        longest = max(earlier)
        if run.distance_km > spike.distance_ratio * longest:
            violations.append(
                Violation(
                    check=Check.RUN_SPIKE,
                    day=run.day,
                    reason=(
                        f"{run.distance_km:.1f} km planned, over {spike.distance_ratio} times "
                        f"the longest run of the {spike.lookback_days} days before "
                        f"({longest:.1f} km)"
                    ),
                )
            )
    return violations
