"""The load of each calendar week, done and targeted by its plan, for the weekly chart.

A week runs Monday to Sunday, as plans do. Its done load sums the sessions of its days
up to today: the systemic load (duration x effort) and the distance on foot, with the
number of sessions whose systemic load is unknown. Its target comes from the latest
version of its plan, by code and never by a model: each coached session counts its
duration times the effort of its zone's band, each fixed commitment its duration times
the effort of its declared intensity, and the target distance on foot sums the planned
distances of the sessions on foot. A commitment without duration or intensity cannot be
targeted, and is counted apart. Sessions on foot without a distance, done or planned, are
counted apart too, each on its side. A week without a plan has no target.
"""

import datetime as dt
from collections.abc import Callable, Sequence

from pydantic import BaseModel, ConfigDict, NonNegativeFloat, NonNegativeInt

from mycoach.activities import ON_FOOT
from mycoach.facts import Intensity
from mycoach.load import SessionLoad
from mycoach.planning_rules import PlanningRules
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.rules import RpeCategoryAnchors
from mycoach.week_plan import WeekPlan, week_days


class WeekTarget(BaseModel):
    """What a week's plan targeted.

    Attributes:
        systemic_load: Duration x effort of its sessions and commitments.
        on_foot_km: Distance of its sessions on foot.
        on_foot_without_distance: Sessions on foot planned without a distance, left out
            of the distance.
        untargeted_commitments: Commitments without duration or intensity, left out.
        plan_version: The version of the plan the target comes from.
    """

    model_config = ConfigDict(frozen=True)

    systemic_load: NonNegativeFloat
    on_foot_km: NonNegativeFloat
    on_foot_without_distance: NonNegativeInt
    untargeted_commitments: NonNegativeInt
    plan_version: int


class WeekLoad(BaseModel):
    """The load of one calendar week, done and targeted.

    Attributes:
        week_start: Its Monday.
        is_current: True for the week of today, still in progress.
        systemic_load: Duration x effort of the sessions done, those of unknown load left
            out.
        unknown_sessions: Sessions done whose systemic load is unknown.
        on_foot_km: Distance done on foot.
        on_foot_without_distance: Sessions on foot done without a known distance, left
            out of the distance.
        target: What its plan targeted, None when the week has no plan.
    """

    model_config = ConfigDict(frozen=True)

    week_start: dt.date
    is_current: bool
    systemic_load: NonNegativeFloat
    unknown_sessions: NonNegativeInt
    on_foot_km: NonNegativeFloat
    on_foot_without_distance: NonNegativeInt
    target: WeekTarget | None


class PlanVersion(BaseModel):
    """The latest version of a week's plan.

    Attributes:
        version: Its version.
        plan: The plan.
    """

    model_config = ConfigDict(frozen=True)

    version: int
    plan: WeekPlan


def weekly_loads(
    weeks: Sequence[dt.date],
    today: dt.date,
    sessions: Sequence[SessionLoad],
    plan_of: Callable[[dt.date], PlanVersion | None],
    rules: PlanningRules,
    anchors: RpeCategoryAnchors,
) -> list[WeekLoad]:
    """Sum the load done in each week and set it against its plan's target.

    Args:
        weeks: The Mondays of the weeks, oldest first.
        today: The athlete's current date, the last day counted.
        sessions: Every session recorded or reported.
        plan_of: The latest version of a week's plan, None without one.
        rules: The planning rules, for the band of each zone.
        anchors: The effort of each band.

    Returns:
        One load per week, in the same order.
    """
    loads: list[WeekLoad] = []
    for monday in weeks:
        days = week_days(monday)
        done = [s for s in sessions if days[0] <= s.day <= min(days[-1], today)]
        planned = plan_of(monday)
        loads.append(
            WeekLoad(
                week_start=monday,
                is_current=days[0] <= today <= days[-1],
                systemic_load=sum(s.systemic_load for s in done if s.systemic_load is not None),
                unknown_sessions=sum(1 for s in done if s.systemic_load is None),
                on_foot_km=sum(s.distance_km for s in done if s.distance_km is not None),
                on_foot_without_distance=sum(
                    1 for s in done if s.on_foot and s.distance_km is None
                ),
                target=None if planned is None else _target(planned, rules, anchors),
            )
        )
    return loads


def _target(planned: PlanVersion, rules: PlanningRules, anchors: RpeCategoryAnchors) -> WeekTarget:
    """Compute what a week's plan targeted.

    Args:
        planned: The latest version of the week's plan.
        rules: The planning rules, for the band of each zone.
        anchors: The effort of each band.

    Returns:
        The target.
    """
    plan = planned.plan
    on_foot = [s for s in plan.sessions if FACT_SPORT_FAMILIES[s.sport] in ON_FOOT]
    sessions = sum(
        s.duration_minutes * _effort(rules.zone_bands.band(s.zone), anchors) for s in plan.sessions
    )
    commitment_loads = [
        c.duration_minutes * _effort(c.intensity, anchors)
        for c in plan.commitments
        if c.duration_minutes is not None and c.intensity is not None
    ]
    return WeekTarget(
        systemic_load=sessions + sum(commitment_loads),
        on_foot_km=sum(s.distance_km for s in on_foot if s.distance_km is not None),
        on_foot_without_distance=sum(1 for s in on_foot if s.distance_km is None),
        untargeted_commitments=len(plan.commitments) - len(commitment_loads),
        plan_version=planned.version,
    )


def _effort(band: Intensity, anchors: RpeCategoryAnchors) -> int:
    """Name the effort a band counts for.

    Args:
        band: The band.
        anchors: The effort of each band.

    Returns:
        Its effort, the middle of its range.
    """
    return anchors.for_intensity(band).rpe
