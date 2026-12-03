"""How what the athlete did, announced or said departs from the current week's plan.

Each departure is a deviation, named by its trigger and day. The coach plans the rest of
the week again by itself when a change brings a deviation that was not there before it,
so a change already accounted for never costs another call. The triggers are the
athlete's choice, recorded in ADR 0022:

- a day said unavailable that holds a coached session still to come;
- a session done or announced that the plan does not hold: on a day without a session
  of its sport family, coached or fixed;
- an effort the athlete gave, rated or as a level, outside the band of the zone planned
  for that session, harder or easier;
- a rule the current version breaks on the days to come after a memory change, read
  from the guardrail report;
- a session to come skipped from the brief of the day, the day staying available.

Efforts estimated from a device are left out: only what the athlete said counts.
"""

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from mycoach.activities import SportFamily
from mycoach.facts import (
    Fact,
    Intensity,
    SessionFact,
    SessionStatus,
    UnavailabilityFact,
    standing_skips,
)
from mycoach.guardrail_report import Finding, GuardrailReport, when
from mycoach.load import EffortSource, SessionLoad
from mycoach.planning_rules import PlanningRules
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import WeekPlan

SAID_BY_THE_ATHLETE = frozenset({EffortSource.RATED, EffortSource.LEVEL})
"""Effort sources the athlete gave, the only ones compared with the plan."""


class Trigger(StrEnum):
    """What makes the coach plan the rest of the week again by itself."""

    UNAVAILABLE_DAY = "unavailable_day"
    UNPLANNED_SESSION = "unplanned_session"
    EFFORT_OUTSIDE_BAND = "effort_outside_band"
    RULE_BROKEN = "rule_broken"
    SKIPPED_SESSION = "skipped_session"


class Deviation(BaseModel):
    """One way the week departs from its plan.

    Two deviations are the same when they say the same thing of the same day, so a
    change that only repeats one, such as an effort rated again in the same band, is
    not a new one.

    Attributes:
        trigger: What it is.
        day: The day concerned, None for the whole week.
        detail: What departs, with the planned value, without the exact figures.
    """

    model_config = ConfigDict(frozen=True)

    trigger: Trigger
    day: dt.date | None
    detail: str


class WeekState(BaseModel):
    """What the deviations of the current week are read from.

    Attributes:
        plan: The latest version of the current week.
        plans_from: The first day a new version would decide.
        today: The athlete's current date.
        sessions: Every session done, recorded or only reported, with its effort.
        facts: Every fact recorded from the athlete's messages.
    """

    model_config = ConfigDict(frozen=True)

    plan: WeekPlan
    plans_from: dt.date
    today: dt.date
    sessions: list[SessionLoad]
    facts: list[Fact]


def deviations(
    state: WeekState, rules: PlanningRules, anchors: RpeCategoryAnchors
) -> frozenset[Deviation]:
    """List how the week departs from its plan, rules aside.

    Args:
        state: The plan and what was done, announced or said.
        rules: The planning rules, for the band of each zone.
        anchors: The bands of the effort scale.

    Returns:
        The deviations; none once no day of the week is left to plan.
    """
    days = state.plan.days()
    if state.plans_from > days[-1]:
        return frozenset()
    return frozenset(
        [
            *_unavailable_days(state),
            *_done_sessions(state, rules, anchors),
            *_announced_sessions(state, rules, anchors),
            *_skipped_sessions(state),
        ]
    )


def broken_rules(state: WeekState, report: GuardrailReport) -> frozenset[Deviation]:
    """Name the rules the current version breaks on the days to come.

    A deviation names the rule, the day and the session or commitment concerned, not the
    figures of the reason, so a rule already broken on a day that breaks it a little more
    is not a new one, while the same rule broken on that day by another session is.

    Args:
        state: The plan and the first day to plan.
        report: The guardrail report of the plan, on the days to come.

    Returns:
        One deviation per violation; none once no day of the week is left to plan.
    """
    if state.plans_from > state.plan.days()[-1]:
        return frozenset()
    return frozenset(
        Deviation(trigger=Trigger.RULE_BROKEN, day=v.day, detail=_rule_detail(v))
        for v in report.violations
    )


def _rule_detail(violation: Finding) -> str:
    """Name a violation without its figures.

    Args:
        violation: A violation of the guardrail report.

    Returns:
        Its day and rule, with the session or commitment concerned when it names one.
    """
    rule = f"{when(violation)}: {violation.check}"
    return rule if violation.subject is None else f"{rule}, {violation.subject}"


def _unavailable_days(state: WeekState) -> list[Deviation]:
    """Find the days said unavailable that still hold a coached session.

    Args:
        state: The plan and the facts.

    Returns:
        One deviation per such day.
    """
    said = {
        f.day
        for f in state.facts
        if isinstance(f, UnavailabilityFact) and f.day >= state.plans_from
    }
    planned = {s.day for s in state.plan.sessions}
    return [
        Deviation(
            trigger=Trigger.UNAVAILABLE_DAY,
            day=day,
            detail=f"{day:%A} said unavailable, a session is planned on it",
        )
        for day in sorted(said & planned)
    ]


def _planned_bands(
    plan: WeekPlan, day: dt.date, family: SportFamily, rules: PlanningRules
) -> list[Intensity] | None:
    """Find what the plan holds on a day for a sport family.

    Args:
        plan: The week.
        day: The day.
        family: The sport family.
        rules: The planning rules, for the band of each zone.

    Returns:
        The bands of the coached sessions of that family on that day, empty when only a
        fixed commitment of that family is there, None when the plan holds neither.
    """
    coached = [
        rules.zone_bands.band(s.zone)
        for s in plan.sessions
        if s.day == day and FACT_SPORT_FAMILIES[s.sport] is family
    ]
    has_commitment = any(
        c.day == day and FACT_SPORT_FAMILIES[c.sport] is family for c in plan.commitments
    )
    if not coached and not has_commitment:
        return None
    return coached


def _departure(
    day: dt.date,
    family: SportFamily | None,
    band: Intensity | None,
    plan: WeekPlan,
    rules: PlanningRules,
) -> Deviation | None:
    """Compare one session, done or announced, with what the plan holds on its day.

    Args:
        day: Its day.
        family: Its sport family, None when the athlete named no sport.
        band: The band of the effort or level the athlete gave, None when not given.
        plan: The week.
        rules: The planning rules.

    Returns:
        The deviation, None when the plan holds it within its band or when it cannot
        be told: a session without sport on a day that holds one.
    """
    has_any_session = any(s.day == day for s in plan.sessions) or any(
        c.day == day for c in plan.commitments
    )
    if family is None:
        if has_any_session:
            return None
        return Deviation(
            trigger=Trigger.UNPLANNED_SESSION,
            day=day,
            detail=f"a session on {day:%A}, a day without any planned",
        )
    bands = _planned_bands(plan, day, family, rules)
    if bands is None:
        return Deviation(
            trigger=Trigger.UNPLANNED_SESSION,
            day=day,
            detail=f"{family} on {day:%A}, not in the plan",
        )
    is_outside_band = band is not None and len(bands) > 0 and band not in bands
    if not is_outside_band:
        return None
    planned = " or ".join(sorted(set(bands)))
    return Deviation(
        trigger=Trigger.EFFORT_OUTSIDE_BAND,
        day=day,
        detail=f"{band} effort for the {family} of {day:%A}, planned {planned}",
    )


def _done_sessions(
    state: WeekState, rules: PlanningRules, anchors: RpeCategoryAnchors
) -> list[Deviation]:
    """Compare the sessions done this week with the plan.

    Args:
        state: The plan and the sessions.
        rules: The planning rules.
        anchors: The bands of the effort scale.

    Returns:
        The deviations of the sessions done.
    """
    days = state.plan.days()
    found: list[Deviation] = []
    for session in state.sessions:
        is_this_week = days[0] <= session.day <= min(days[-1], state.today)
        if not is_this_week:
            continue
        is_said = session.effort_source in SAID_BY_THE_ATHLETE
        band = None if session.effort is None or not is_said else anchors.band_of(session.effort)
        departure = _departure(session.day, session.sport_family, band, state.plan, rules)
        if departure is not None:
            found.append(departure)
    return found


def _announced_sessions(
    state: WeekState, rules: PlanningRules, anchors: RpeCategoryAnchors
) -> list[Deviation]:
    """Compare the sessions announced for the days to come with the plan.

    Args:
        state: The plan and the facts.
        rules: The planning rules.
        anchors: The bands of the effort scale, for an effort announced as a number.

    Returns:
        The deviations of the sessions announced.
    """
    announced = [
        f for f in state.facts if isinstance(f, SessionFact) and f.status is SessionStatus.ANNOUNCED
    ]
    found: list[Deviation] = []
    for fact in announced:
        if fact.day is None or not state.plans_from <= fact.day <= state.plan.days()[-1]:
            continue
        family = None if fact.sport is None else FACT_SPORT_FAMILIES[fact.sport]
        band = fact.intensity if fact.effort is None else anchors.band_of(fact.effort)
        departure = _departure(fact.day, family, band, state.plan, rules)
        if departure is not None:
            found.append(departure)
    return found


def _skipped_sessions(state: WeekState) -> list[Deviation]:
    """Find the sessions to come the athlete skipped that the plan still holds.

    Args:
        state: The plan and the facts.

    Returns:
        One deviation per session skipped, by day, sport and part of the day.
    """
    skipped = {
        (f.day, f.sport, f.slot) for f in standing_skips(state.facts) if f.day >= state.plans_from
    }
    planned = {(s.day, s.sport, s.slot) for s in state.plan.sessions}
    return [
        Deviation(
            trigger=Trigger.SKIPPED_SESSION,
            day=day,
            detail=f"the {sport} session of the {slot} of {day:%A} skipped",
        )
        for day, sport, slot in sorted(skipped & planned)
    ]
