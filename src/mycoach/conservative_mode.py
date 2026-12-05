"""Conservative mode for a body area the athlete said painful.

While an area is painful, no coached session in a sport that loads it may be hard, as
the pain card describes: code can check it, so the plan is refused when one is. A hard
fixed commitment that loads it stays as declared, since it is not the coach's to move,
and is shown as a notice. The mode lasts as long as the area is said painful.
"""

from collections.abc import Sequence

from mycoach.athlete_health import AthleteHealth, BodyArea, HealthStatus
from mycoach.guardrail_report import Check, Finding, GuardrailReport
from mycoach.hardness import commitment_is_hard, session_is_hard
from mycoach.planning_rules import PlanningRules
from mycoach.week_plan import WeekPlan


def painful_areas(health: AthleteHealth | None) -> list[BodyArea]:
    """List the body areas the athlete said painful.

    Args:
        health: The health file, None when not saved.

    Returns:
        The areas, in the order of the file; none when nothing is said.
    """
    if health is None:
        return []
    return [entry.area for entry in health.areas if entry.status is HealthStatus.PAINFUL]


def on_painful_areas(
    plan: WeekPlan, painful: Sequence[BodyArea], rules: PlanningRules
) -> GuardrailReport:
    """Find the hard sessions and commitments in a sport that loads a painful area.

    Args:
        plan: The week.
        painful: The areas said painful.
        rules: The planning rules, for what is hard and what loads each area.

    Returns:
        A violation per hard coached session, a notice per hard commitment, for each
        painful area it loads.
    """
    loaded_by = rules.conservative.loaded_by
    violations = [
        Finding(
            check=Check.CONSERVATIVE_MODE,
            day=s.day,
            reason=(
                f"{s.title} is hard in {s.sport.label}, which loads the {area.label} you said "
                "painful: keep it easy or move the load to a sport that spares it"
            ),
            subject=s.title,
        )
        for area in painful
        for s in plan.sessions
        if s.sport in loaded_by[area] and session_is_hard(s, rules)
    ]
    notices = [
        Finding(
            check=Check.CONSERVATIVE_MODE,
            day=c.day,
            reason=(
                f"{c.name} is hard and loads the {area.label} you said painful; it stays as "
                "you declared it"
            ),
            subject=c.name,
        )
        for area in painful
        for c in plan.commitments
        if c.sport in loaded_by[area] and commitment_is_hard(c, rules)
    ]
    return GuardrailReport(violations=violations, notices=notices)
