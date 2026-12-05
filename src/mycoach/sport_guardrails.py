"""The guardrail on the sports the athlete said they do not practise.

A coached session in such a sport is refused, as code can check it: the athlete said
the sport has no place in their season, so no plan may put it there. Fixed commitments
stay as declared, whatever their sport.
"""

from collections.abc import Sequence

from mycoach.athlete_sports import AthleteSports, SportRole
from mycoach.facts import Sport
from mycoach.guardrail_report import Check, Finding
from mycoach.week_plan import WeekPlan


def not_practised(sports: AthleteSports | None) -> list[Sport]:
    """List the sports the athlete said they do not practise.

    Args:
        sports: The sports file, None when not saved.

    Returns:
        The sports, in the order of the file; none when nothing is said.
    """
    if sports is None:
        return []
    return [entry.sport for entry in sports.sports if entry.role is SportRole.NOT_PRACTISED]


def in_sports_not_practised(plan: WeekPlan, refused: Sequence[Sport]) -> list[Finding]:
    """Find coached sessions in a sport the athlete said they do not practise.

    Args:
        plan: The week.
        refused: The sports the athlete said they do not practise.

    Returns:
        One violation per such session.
    """
    return [
        Finding(
            check=Check.SPORTS,
            day=s.day,
            reason=(
                f"{s.title} planned in {s.sport.value.replace('_', ' ')}, a sport you said "
                "you do not practise"
            ),
            subject=s.title,
        )
        for s in plan.sessions
        if s.sport in refused
    ]
