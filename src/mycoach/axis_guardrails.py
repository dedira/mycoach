"""Guardrail on a week's axis: its coached sessions must work the energy system it names.

The planner states the axis of the week; this check refuses an axis the sessions do not
support, so the model repairs either the sessions or the axis.
"""

import datetime as dt

from mycoach.guardrail_report import Check, Finding
from mycoach.planning_rules import PlanningRules, Zone
from mycoach.week_plan import EnergySystem, WeekPlan


def axis_supported(plan: WeekPlan, rules: PlanningRules, first: dt.date) -> list[Finding]:
    """Check that the week's sessions support the energy system it is built on.

    Args:
        plan: The whole week, the days already past included.
        rules: The planning rules.
        first: The first day planned.

    Returns:
        The violations; none for a plan without a goal.
    """
    if plan.goal is None:
        return []
    rule = rules.axis
    system = plan.goal.energy_system
    match system:
        case EnergySystem.ANAEROBIC_LACTIC:
            return _has_zone(plan, system, rule.lactic_zone)
        case EnergySystem.ANAEROBIC_ALACTIC:
            return _has_zone(plan, system, rule.alactic_zone)
        case EnergySystem.AEROBIC:
            return _stays_below(plan, rule.aerobic_top_zone, first)


def _has_zone(plan: WeekPlan, system: EnergySystem, zone: Zone) -> list[Finding]:
    """Require at least one session of the week in a zone.

    A session of a day already past counts, since the plan keeps those days.

    Args:
        plan: The whole week.
        system: The week's axis.
        zone: The zone the axis requires.

    Returns:
        A violation for the whole week when no session is in that zone.
    """
    has_session_in_zone = any(s.zone == zone for s in plan.sessions)
    if has_session_in_zone:
        return []
    reason = f"the week's axis is {system} but no session is in zone {zone}"
    return [Finding(check=Check.WEEK_AXIS, day=None, reason=reason)]


def _stays_below(plan: WeekPlan, top: Zone, first: dt.date) -> list[Finding]:
    """Refuse sessions above the top zone of the axis.

    Only the days from the first planned count, those before being out of reach.

    Args:
        plan: The whole week.
        top: The highest zone the axis allows.
        first: The first day planned.

    Returns:
        One violation per session above that zone, on its day.
    """
    return [
        Finding(
            check=Check.WEEK_AXIS,
            day=s.day,
            reason=f"{s.title}: zone {s.zone} in an aerobic week, at most zone {top}",
            subject=s.title,
        )
        for s in plan.sessions
        if s.day >= first and s.zone > top
    ]
