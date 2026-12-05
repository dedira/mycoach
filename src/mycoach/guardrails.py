"""Deterministic checks of a planned week against the athlete's constraints and the rules.

Every plan is checked before it is shown. A violation names the rule or constraint it
breaks, with the numbers, so the planner can repair the plan and the athlete can see
why. A notice is shown but does not reject the plan: a gap in the data, or a limit that
the athlete's own commitments already reach.

Windows reach back before the week: hard sessions and runs of the previous days, and a
match of the day before, count.
"""

import datetime as dt
from collections.abc import Sequence

from mycoach.activities import SportFamily
from mycoach.axis_guardrails import axis_supported
from mycoach.constraints import AthleteConstraints, CommitmentKind
from mycoach.days import WEEKDAY_ORDER
from mycoach.facts import Sport
from mycoach.guardrail_report import Check, Finding, GuardrailReport, History
from mycoach.planning_rules import PlanningRules, at_least
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.rules import RunningSessionSpike
from mycoach.running_guardrails import run_spikes, weekly_volume
from mycoach.sport_guardrails import in_sports_not_practised
from mycoach.week_plan import PlannedCommitment, PlannedSession, WeekPlan, commitments_on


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
    refused_sports: Sequence[Sport],
) -> GuardrailReport:
    """Check a planned week against the athlete's constraints and the coaching rules.

    When the history holds the week so far, only the days from its first day planned are
    checked, and what was done on the days before counts in place of what was planned.
    The axis check is the exception: a session planned on a day past counts toward the
    axis, since the history keeps no zone of what was done.

    Args:
        plan: The week.
        constraints: The athlete's constraints.
        rules: The planning rules.
        spike: The run spike rule.
        history: Hard sessions and runs of the days before the week.
        refused_sports: The sports the athlete said they do not practise; none when
            nothing is said, given explicitly so no caller skips the check unseen.

    Returns:
        The violations and the notices, by day.
    """
    first = history.plans_from(plan.week_start)
    days = [day for day in plan.days() if day >= first]
    planned = plan.from_day(first)
    violations: list[Finding] = []
    notices: list[Finding] = []
    violations.extend(_commitments_changed(planned, constraints, days))
    violations.extend(_over_availability(planned, constraints))
    violations.extend(_on_unavailable_days(planned, history))
    violations.extend(in_sports_not_practised(planned, refused_sports))
    hard = _hard_sessions(planned, rules, history, days)
    violations.extend(hard.violations)
    notices.extend(hard.notices)
    violations.extend(_runs_after_matches(planned, constraints, rules))
    runs = run_spikes(planned, spike, history)
    violations.extend(runs.violations)
    notices.extend(runs.notices)
    volume = weekly_volume(planned, rules, history)
    violations.extend(volume.violations)
    notices.extend(volume.notices)
    violations.extend(_rest_days(planned, rules, history))
    violations.extend(_strength(planned, rules, history))
    violations.extend(axis_supported(plan, rules, first))
    return GuardrailReport(
        violations=sorted(violations, key=_order),
        notices=sorted(notices, key=_order),
    )


def _order(finding: Finding) -> tuple[dt.date, str]:
    """Order findings: the whole week first, then by day and check.

    Args:
        finding: A finding.

    Returns:
        Its sort key.
    """
    return (finding.day or dt.date.min, finding.check)


def _commitments_changed(
    plan: WeekPlan, constraints: AthleteConstraints, days: Sequence[dt.date]
) -> list[Finding]:
    """Refuse a plan whose commitments are not exactly the declared ones.

    Args:
        plan: The week, from its first day planned.
        constraints: The athlete's constraints.
        days: The days planned.

    Returns:
        One violation per declared commitment missing or changed, and per commitment of
        the plan that is not declared, as after an edit of the constraints.
    """
    declared = commitments_on(constraints, days)
    missing = [c for c in declared if c not in plan.commitments]
    extra = [c for c in plan.commitments if c not in declared]
    return [
        *(
            Finding(
                check=Check.COMMITMENTS,
                day=c.day,
                reason=f"{c.name} is declared but missing from the plan, or changed",
                subject=c.name,
            )
            for c in missing
        ),
        *(
            Finding(
                check=Check.COMMITMENTS,
                day=c.day,
                reason=f"{c.name} is in the plan but not declared like this",
                subject=c.name,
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
                subject=s.title,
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
            subject=s.title,
        )
        for s in plan.sessions
        if s.day in history.unavailable_days
    ]


def _hard_sessions(
    plan: WeekPlan, rules: PlanningRules, history: History, days: Sequence[dt.date]
) -> GuardrailReport:
    """Count hard sessions in every window that ends in the week.

    Commitments and the days before the week are fixed: when they alone exceed the cap
    it is a notice. Each coached hard session in a window over the cap is rejected once,
    on its own day, so a repair knows which session to move.

    Args:
        plan: The week.
        rules: The planning rules.
        history: Hard sessions of the days before.
        days: The days planned, the windows ending on them are counted.

    Returns:
        The violations and the notices.
    """
    cap = rules.hard_cap
    fixed = [*history.hard_days, *(c.day for c in plan.commitments if commitment_is_hard(c, rules))]
    coached = [i for i, s in enumerate(plan.sessions) if session_is_hard(s, rules)]
    worst: dict[int, int] = {}
    notices: list[Finding] = []
    for day in days:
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
            subject=plan.sessions[index].title,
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
                findings.append(
                    Finding(
                        check=Check.MATCH_RECOVERY,
                        day=session.day,
                        reason=reason,
                        subject=session.title,
                    )
                )
    return findings


def _rest_days(plan: WeekPlan, rules: PlanningRules, history: History) -> list[Finding]:
    """Require days without any session, coached or fixed.

    Args:
        plan: The week, from its first day planned.
        rules: The planning rules.
        history: The days of the week already past with a session done.

    Returns:
        A violation when the week has too few of them.
    """
    done = [] if history.week_so_far is None else history.week_so_far.active_days
    busy = {s.day for s in plan.sessions} | {c.day for c in plan.commitments} | set(done)
    rest = [day for day in plan.days() if day not in busy]
    needed = rules.rest_days.min_rest_days
    if len(rest) >= needed:
        return []
    reason = f"{len(rest)} days without any session, at least {needed}"
    return [Finding(check=Check.REST_DAYS, day=None, reason=reason)]


def _strength(plan: WeekPlan, rules: PlanningRules, history: History) -> list[Finding]:
    """Require strength or mobility sessions for the injury areas.

    Args:
        plan: The week, from its first day planned.
        rules: The planning rules.
        history: The strength sessions already done in the week.

    Returns:
        A violation when the week has too few of them.
    """
    done = 0 if history.week_so_far is None else history.week_so_far.strength_sessions
    sessions = done + sum(1 for s in plan.sessions if s.sport is Sport.STRENGTH)
    needed = rules.strength.min_sessions
    if sessions >= needed:
        return []
    reason = f"{sessions} strength or mobility sessions, at least {needed}"
    return [Finding(check=Check.STRENGTH, day=None, reason=reason)]
