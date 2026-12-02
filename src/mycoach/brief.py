"""The brief of the day: today's sessions in the latest version of the week, and why.

Each coached session of today comes with its purpose, its structure and its effort band,
and says whether it is still planned, done or skipped: done once a session of its sport
family is recorded or reported today, skipped once the athlete said so from the brief.
The brief also shows what was done and announced today, and the week's rationale, so the
athlete sees the day as the coach sees it.
"""

import datetime as dt
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, NonNegativeInt, PositiveFloat, PositiveInt

from mycoach.activities import SportFamily
from mycoach.constraints import Slot
from mycoach.facts import Fact, Intensity, SessionFact, SessionStatus, SkippedSessionFact, Sport
from mycoach.load import FACT_SPORT_FAMILIES, EffortSource, SessionLoad
from mycoach.plan_store import PlanAuthor, StoredPlan
from mycoach.planning_rules import PlanningRules, Zone
from mycoach.week_plan import PlannedCommitment, WeekGoal


class SessionState(StrEnum):
    """Where a session of today stands."""

    PLANNED = "planned"
    DONE = "done"
    SKIPPED = "skipped"


class BriefSession(BaseModel):
    """One coached session of today, as the brief shows it.

    Attributes:
        index: Its place among today's sessions of the version, which the actions name.
        title: Short name.
        sport: Its sport.
        slot: Part of the day.
        zone: Main zone.
        band: Effort band of that zone.
        duration_minutes: Planned duration.
        distance_km: Planned distance, None when not planned.
        is_key: True for a session the week is built around.
        purpose: Why it is in the week.
        description: Structure, targets and a feel cue.
        state: Still planned, done or skipped.
    """

    model_config = ConfigDict(frozen=True)

    index: NonNegativeInt
    title: str
    sport: Sport
    slot: Slot
    zone: Zone
    band: Intensity
    duration_minutes: PositiveInt
    distance_km: PositiveFloat | None
    is_key: bool
    purpose: str
    description: str
    state: SessionState


class DoneToday(BaseModel):
    """A session recorded or reported today.

    Attributes:
        sport: Its sport key, None when the athlete named none.
        duration_minutes: Its duration, None when unknown.
        effort: Its effort, None when unknown.
        effort_source: Where that effort comes from.
    """

    model_config = ConfigDict(frozen=True)

    sport: str | None
    duration_minutes: float | None
    effort: int | None
    effort_source: EffortSource


class AnnouncedToday(BaseModel):
    """A session the athlete announced for today, without their words for it.

    Attributes:
        sport: Its sport, None when not said.
        duration_minutes: Its duration, None when not said.
        intensity: Its intensity, None when not said.
    """

    model_config = ConfigDict(frozen=True)

    sport: Sport | None
    duration_minutes: int | None
    intensity: Intensity | None


class TodayBrief(BaseModel):
    """The brief of the day.

    Attributes:
        day: Today.
        plan_version: Version of the week it comes from, which the actions name.
        plan_author: Who made that version.
        sessions: Today's coached sessions, in the version's order.
        commitments: Today's fixed commitments.
        rationale: The intent of the week, in the coach's words.
        goal: What the week is for, None for a plan stored before plans had a goal.
        done: Sessions recorded or reported today.
        announced: Sessions announced for today.
    """

    model_config = ConfigDict(frozen=True)

    day: dt.date
    plan_version: PositiveInt
    plan_author: PlanAuthor
    sessions: list[BriefSession]
    commitments: list[PlannedCommitment]
    rationale: str
    goal: WeekGoal | None
    done: list[DoneToday]
    announced: list[AnnouncedToday]


def brief_of(
    stored: StoredPlan,
    today: dt.date,
    done: Sequence[SessionLoad],
    facts: Sequence[Fact],
    rules: PlanningRules,
) -> TodayBrief:
    """Build the brief of today from the latest version of the week.

    Args:
        stored: The latest version of the current week.
        today: The athlete's current date.
        done: Sessions recorded or reported, with their efforts.
        facts: Every fact recorded.
        rules: The planning rules, for the band of each zone.

    Returns:
        The brief.
    """
    done_today = [s for s in done if s.day == today]
    done_families = {s.sport_family for s in done_today}
    skipped = {
        FACT_SPORT_FAMILIES[f.sport]
        for f in facts
        if isinstance(f, SkippedSessionFact) and f.day == today
    }
    sessions = [s for s in stored.plan.sessions if s.day == today]
    return TodayBrief(
        day=today,
        plan_version=stored.version,
        plan_author=stored.author,
        sessions=[
            BriefSession(
                index=index,
                title=s.title,
                sport=s.sport,
                slot=s.slot,
                zone=s.zone,
                band=rules.zone_bands.band(s.zone),
                duration_minutes=s.duration_minutes,
                distance_km=s.distance_km,
                is_key=s.is_key,
                purpose=s.purpose,
                description=s.description,
                state=_state(FACT_SPORT_FAMILIES[s.sport], done_families, skipped),
            )
            for index, s in enumerate(sessions)
        ],
        commitments=[c for c in stored.plan.commitments if c.day == today],
        rationale=stored.plan.rationale,
        goal=stored.plan.goal,
        done=[
            DoneToday(
                sport=s.sport,
                duration_minutes=s.duration_minutes,
                effort=s.effort,
                effort_source=s.effort_source,
            )
            for s in done_today
        ],
        announced=[
            AnnouncedToday(
                sport=f.sport, duration_minutes=f.duration_minutes, intensity=f.intensity
            )
            for f in facts
            if isinstance(f, SessionFact) and f.status is SessionStatus.ANNOUNCED and f.day == today
        ],
    )


def todays_sessions(stored: StoredPlan, today: dt.date) -> list[int]:
    """List the places of today's sessions in the version, in the brief's order.

    Args:
        stored: The latest version of the current week.
        today: The athlete's current date.

    Returns:
        Their places among the version's sessions.
    """
    return [place for place, s in enumerate(stored.plan.sessions) if s.day == today]


def _state(
    family: SportFamily, done: set[SportFamily | None], skipped: set[SportFamily]
) -> SessionState:
    """Tell where a session stands from what was done and skipped today.

    Args:
        family: Its sport family.
        done: The sport families of the sessions done today.
        skipped: The sport families the athlete skipped today.

    Returns:
        Skipped first, as the athlete's own word, then done, else planned.
    """
    if family in skipped:
        return SessionState.SKIPPED
    if family in done:
        return SessionState.DONE
    return SessionState.PLANNED
