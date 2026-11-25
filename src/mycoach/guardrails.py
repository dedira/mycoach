"""Deterministic checks of a planned week against the athlete's constraints and the rules.

Every plan is checked before it is shown. A violation names the rule or constraint it
breaks, with the numbers, so the planner can repair the plan and the athlete can see
why. A notice is shown but does not reject the plan: a gap in the data, or a limit that
the athlete's own commitments already reach.

Windows reach back before the week: hard sessions and runs of the previous days, and a
match of the day before, count.
"""

import datetime as dt
import math
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, NonNegativeInt

from mycoach.activities import SportFamily
from mycoach.constraints import AthleteConstraints, CommitmentKind
from mycoach.days import DAYS_IN_WEEK, WEEKDAY_ORDER
from mycoach.facts import Sport
from mycoach.load import FACT_SPORT_FAMILIES
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.rules import RunningSessionSpike
from mycoach.run_spikes import DatedRun, check_runs
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekPlan, commitments_on

WEEK_LABEL = "Week"
"""Names a finding about the whole week, where a weekday would be."""

TENTHS = 10
"""Tenths in a kilometre, to round the weekly cap down to a tenth."""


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


def commitment_is_hard(commitment: PlannedCommitment, rules: PlanningRules) -> bool:
    """Tell whether a commitment counts as hard.

    Args:
        commitment: The commitment.
        rules: The planning rules.

    Returns:
        True for a match whatever its declared intensity, since a match is assumed hard
        for planning, as the water-polo card says; otherwise True from the cap's band up,
        and True when the intensity is not declared, the cautious side.
    """
    if commitment.kind is CommitmentKind.MATCH or commitment.intensity is None:
        return True
    return at_least(commitment.intensity, rules.hard_cap.hard_from_band)


def session_is_hard(session: PlannedSession, rules: PlanningRules) -> bool:
    """Tell whether a coached session counts as hard.

    Args:
        session: The session.
        rules: The planning rules.

    Returns:
        True when its zone's band reaches the cap's band.
    """
    return at_least(rules.zone_bands.band(session.zone), rules.hard_cap.hard_from_band)


def check_week(
    plan: WeekPlan,
    constraints: AthleteConstraints,
    rules: PlanningRules,
    spike: RunningSessionSpike,
    history: History,
) -> GuardrailReport:
    """Check a planned week against the athlete's constraints and the coaching rules.

    Args:
        plan: The week.
        constraints: The athlete's constraints.
        rules: The planning rules.
        spike: The run spike rule.
        history: Hard sessions and runs of the days before the week.

    Returns:
        The violations and the notices, by day.
    """
    violations: list[Finding] = []
    notices: list[Finding] = []
    violations.extend(_commitments_changed(plan, constraints))
    violations.extend(_over_availability(plan, constraints))
    violations.extend(_on_unavailable_days(plan, history))
    hard = _hard_sessions(plan, rules, history)
    violations.extend(hard.violations)
    notices.extend(hard.notices)
    violations.extend(_runs_after_matches(plan, constraints, rules))
    runs = _run_spikes(plan, spike, history)
    violations.extend(runs.violations)
    notices.extend(runs.notices)
    volume = _weekly_volume(plan, rules, history)
    violations.extend(volume.violations)
    notices.extend(volume.notices)
    violations.extend(_rest_days(plan, rules))
    violations.extend(_strength(plan, rules))
    return GuardrailReport(
        violations=sorted(violations, key=_order),
        notices=sorted(notices, key=_order),
    )


def when(finding: Finding) -> str:
    """Name the day of a finding.

    Args:
        finding: A finding.

    Returns:
        Its weekday, or `WEEK_LABEL` for a finding about the whole week.
    """
    return WEEK_LABEL if finding.day is None else f"{finding.day:%A}"


def _order(finding: Finding) -> tuple[dt.date, str]:
    """Order findings: the whole week first, then by day and check.

    Args:
        finding: A finding.

    Returns:
        Its sort key.
    """
    return (finding.day or dt.date.min, finding.check)


def _commitments_changed(plan: WeekPlan, constraints: AthleteConstraints) -> list[Finding]:
    """Refuse a plan whose commitments are not exactly the declared ones.

    Args:
        plan: The week.
        constraints: The athlete's constraints.

    Returns:
        One violation per declared commitment missing or changed, and per commitment of
        the plan that is not declared, as after an edit of the constraints.
    """
    declared = commitments_on(constraints, plan.days())
    missing = [c for c in declared if c not in plan.commitments]
    extra = [c for c in plan.commitments if c not in declared]
    return [
        *(
            Finding(
                check=Check.COMMITMENTS,
                day=c.day,
                reason=f"{c.name} is declared but missing from the plan, or changed",
            )
            for c in missing
        ),
        *(
            Finding(
                check=Check.COMMITMENTS,
                day=c.day,
                reason=f"{c.name} is in the plan but not declared like this",
            )
            for c in extra
        ),
    ]


def _over_availability(plan: WeekPlan, constraints: AthleteConstraints) -> list[Finding]:
    """Find coached sessions outside the athlete's time or slots.

    Args:
        plan: The week.
        constraints: The athlete's constraints.

    Returns:
        One violation per day over its minutes or without known minutes, and one per
        session in a slot the athlete does not have that day, when the day is known.
    """
    findings: list[Finding] = []
    for day in plan.days():
        coached = [s for s in plan.sessions if s.day == day]
        if not coached:
            continue
        available = constraints.availability.of(WEEKDAY_ORDER[day.weekday()])
        planned = sum(s.duration_minutes for s in coached)
        if available.minutes is None:
            reason = f"{planned} min planned, but the available time of this day is unknown"
            findings.append(Finding(check=Check.AVAILABILITY, day=day, reason=reason))
            continue
        if planned > available.minutes:
            reason = f"{planned} min planned for {available.minutes} min available"
            findings.append(Finding(check=Check.AVAILABILITY, day=day, reason=reason))
        findings.extend(
            Finding(
                check=Check.AVAILABILITY,
                day=day,
                reason=f"{s.title} planned in the {s.slot}, not an available slot of this day",
            )
            for s in coached
            if s.slot not in available.slots
        )
    return findings


def _on_unavailable_days(plan: WeekPlan, history: History) -> list[Finding]:
    """Find coached sessions on a day the athlete said they cannot train.

    Args:
        plan: The week.
        history: What the athlete said, among the rest.

    Returns:
        One violation per such session; fixed commitments stay as declared.
    """
    return [
        Finding(
            check=Check.AVAILABILITY,
            day=s.day,
            reason=f"{s.title} planned on a day you said you cannot train",
        )
        for s in plan.sessions
        if s.day in history.unavailable_days
    ]


def _hard_sessions(plan: WeekPlan, rules: PlanningRules, history: History) -> GuardrailReport:
    """Count hard sessions in every window that ends in the week.

    Commitments and the days before the week are fixed: when they alone exceed the cap
    it is a notice. Each coached hard session in a window over the cap is rejected once,
    on its own day, so a repair knows which session to move.

    Args:
        plan: The week.
        rules: The planning rules.
        history: Hard sessions of the days before.

    Returns:
        The violations and the notices.
    """
    cap = rules.hard_cap
    fixed = [*history.hard_days, *(c.day for c in plan.commitments if commitment_is_hard(c, rules))]
    coached = [i for i, s in enumerate(plan.sessions) if session_is_hard(s, rules)]
    worst: dict[int, int] = {}
    notices: list[Finding] = []
    for day in plan.days():
        start = day - dt.timedelta(days=cap.window_days - 1)
        fixed_count = sum(1 for d in fixed if start <= d <= day)
        in_window = [i for i in coached if start <= plan.sessions[i].day <= day]
        total = fixed_count + len(in_window)
        if total <= cap.max_hard_sessions:
            continue
        if not in_window:
            reason = (
                f"{total} hard sessions from your commitments and the days before in the "
                f"{cap.window_days} days to this day, at most {cap.max_hard_sessions}"
            )
            notices.append(Finding(check=Check.HARD_SESSIONS, day=day, reason=reason))
        for index in in_window:
            worst[index] = max(total, worst.get(index, 0))
    violations = [
        Finding(
            check=Check.HARD_SESSIONS,
            day=plan.sessions[index].day,
            reason=(
                f"{plan.sessions[index].title}: makes {total} hard sessions in "
                f"{cap.window_days} days, at most {cap.max_hard_sessions}"
            ),
        )
        for index, total in sorted(worst.items())
    ]
    if history.unrated_sessions:
        notices.append(
            Finding(
                check=Check.HARD_SESSIONS,
                day=None,
                reason=(
                    "sessions of the days before without effort, not counted: "
                    f"{history.unrated_sessions}"
                ),
            )
        )
    return GuardrailReport(violations=violations, notices=notices)


def _match_end(match: PlannedCommitment) -> dt.datetime:
    """Find when a match ends, as late as its day allows when its time is not known.

    Args:
        match: The match.

    Returns:
        Its end: start plus duration, else the end of its day, the cautious side.
    """
    if match.start is None or match.duration_minutes is None:
        return dt.datetime.combine(match.day, dt.time.max)
    start = dt.datetime.combine(match.day, match.start)
    return start + dt.timedelta(minutes=match.duration_minutes)


def _runs_after_matches(
    plan: WeekPlan, constraints: AthleteConstraints, rules: PlanningRules
) -> list[Finding]:
    """Find hard runs planned too soon after a water-polo match.

    A planned run has a slot, not a time: it is flagged when its day starts before the
    end of the recovery delay, so on the match day and, for 24 hours, on the next day.
    A match of the day before the week counts.

    Args:
        plan: The week.
        constraints: The athlete's constraints.
        rules: The planning rules.

    Returns:
        One violation per hard run inside a recovery delay.
    """
    recovery = rules.match_recovery
    day_before = plan.week_start - dt.timedelta(days=1)
    matches = [
        c
        for c in commitments_on(constraints, [day_before, *plan.days()])
        if c.kind is CommitmentKind.MATCH and c.sport is Sport.WATER_POLO
    ]
    findings: list[Finding] = []
    for match in matches:
        until = _match_end(match) + dt.timedelta(hours=recovery.hours_after_match)
        for session in plan.sessions:
            is_run = FACT_SPORT_FAMILIES[session.sport] is SportFamily.RUNNING
            band = rules.zone_bands.band(session.zone)
            is_hard_run = is_run and at_least(band, recovery.hard_running_from_band)
            day_start = dt.datetime.combine(session.day, dt.time.min)
            if is_hard_run and match.day <= session.day and day_start < until:
                reason = (
                    f"{session.title}: hard run less than {recovery.hours_after_match} h "
                    f"after the water-polo match of {match.day:%A %Y-%m-%d}"
                )
                findings.append(Finding(check=Check.MATCH_RECOVERY, day=session.day, reason=reason))
    return findings


def _run_spikes(plan: WeekPlan, spike: RunningSessionSpike, history: History) -> GuardrailReport:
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
            violations.append(Finding(check=Check.RUN_SPIKE, day=run.day, reason=reason))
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


def _weekly_volume(plan: WeekPlan, rules: PlanningRules, history: History) -> GuardrailReport:
    """Cap the running distance of the week against the recent weekly mean.

    Args:
        plan: The week.
        rules: The planning rules.
        history: Runs of the weeks before and how far the history goes.

    Returns:
        A violation over the cap, including any running without a week of history,
        and a notice for running commitments, whose distance is not known.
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
    planned = running_distance(plan)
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


def _rest_days(plan: WeekPlan, rules: PlanningRules) -> list[Finding]:
    """Require days without any session, coached or fixed.

    Args:
        plan: The week.
        rules: The planning rules.

    Returns:
        A violation when the week has too few of them.
    """
    busy = {s.day for s in plan.sessions} | {c.day for c in plan.commitments}
    rest = [day for day in plan.days() if day not in busy]
    needed = rules.rest_days.min_rest_days
    if len(rest) >= needed:
        return []
    reason = f"{len(rest)} days without any session, at least {needed}"
    return [Finding(check=Check.REST_DAYS, day=None, reason=reason)]


def _strength(plan: WeekPlan, rules: PlanningRules) -> list[Finding]:
    """Require strength or mobility sessions for the injury areas.

    Args:
        plan: The week.
        rules: The planning rules.

    Returns:
        A violation when the week has too few of them.
    """
    sessions = sum(1 for s in plan.sessions if s.sport is Sport.STRENGTH)
    needed = rules.strength.min_sessions
    if sessions >= needed:
        return []
    reason = f"{sessions} strength or mobility sessions, at least {needed}"
    return [Finding(check=Check.STRENGTH, day=None, reason=reason)]
