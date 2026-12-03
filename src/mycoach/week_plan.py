"""A week of training, Monday to Sunday: fixed commitments and coached sessions.

The athlete's fixed commitments are placed by code, the coached sessions around them.
Commitments are copied from the athlete's constraints with their declared time and
intensity, so a proposal can neither move, drop nor soften them. The plan carries no
load figure: the code derives efforts from zones and checks the plan against the rules.
"""

import datetime as dt
from collections.abc import Sequence
from enum import StrEnum
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    model_validator,
)

from mycoach.activities import SportFamily
from mycoach.constraints import AthleteConstraints, CommitmentKind, Slot
from mycoach.days import DAYS_IN_WEEK, WEEKDAY_ORDER, Weekday
from mycoach.facts import Intensity, Sport
from mycoach.planning_rules import Zone
from mycoach.report_matching import FACT_SPORT_FAMILIES


class EnergySystem(StrEnum):
    """The energy system a week of training is built around, its axis."""

    AEROBIC = "aerobic"
    ANAEROBIC_LACTIC = "anaerobic_lactic"
    ANAEROBIC_ALACTIC = "anaerobic_alactic"


class WeekGoal(BaseModel):
    """What a week of training is for.

    Attributes:
        energy_system: The energy system the week mainly develops or maintains.
        sport: The sport the week targets, or None for a general week, across sports.
        summary: Which system, why now, and whether the week builds, consolidates or
            maintains it, in one or two sentences.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    energy_system: EnergySystem
    sport: Sport | None
    summary: str = Field(min_length=1)


class PlannedCommitment(BaseModel):
    """A fixed commitment on its day, as the athlete declared it.

    Attributes:
        name: The athlete's name for it.
        kind: Practice, match or other.
        sport: Its sport.
        day: Its day.
        start: Start time, None when not given.
        duration_minutes: Duration, None when not given.
        intensity: Declared intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    kind: CommitmentKind
    sport: Sport
    day: dt.date
    start: dt.time | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None


class PlannedSession(BaseModel):
    """One coached session.

    Attributes:
        day: Its day.
        slot: Part of the day, one the athlete is available in.
        sport: Its sport.
        title: Short name, such as "Long run".
        purpose: Why it is in the week.
        zone: Main zone of the 7-zone table.
        duration_minutes: Planned duration.
        distance_km: Planned distance, required for running and trail running.
        is_key: True for a session the week is built around.
        description: Structure, targets in the athlete's references and a feel cue.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    day: dt.date
    slot: Slot
    sport: Sport
    title: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    zone: Zone
    duration_minutes: PositiveInt
    distance_km: PositiveFloat | None
    is_key: bool
    description: str = Field(min_length=1)

    @model_validator(mode="after")
    def _runs_have_a_distance(self) -> Self:
        """Require a distance for a run, so its length can be checked.

        Returns:
            The session, unchanged.

        Raises:
            ValueError: A run has no distance.
        """
        is_run = FACT_SPORT_FAMILIES[self.sport] is SportFamily.RUNNING
        if is_run and self.distance_km is None:
            raise ValueError("a run needs a planned distance")
        return self


class WeekPlan(BaseModel):
    """One week, Monday to Sunday.

    Attributes:
        week_start: Monday of the week.
        commitments: Fixed commitments of the week, placed by code.
        sessions: Coached sessions, in any order.
        rationale: The intent of the week, in a few sentences.
        goal: What the week is for; None for a plan stored before plans had a goal.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    week_start: dt.date
    commitments: list[PlannedCommitment]
    sessions: list[PlannedSession]
    rationale: str = Field(min_length=1)
    goal: WeekGoal | None = None

    @model_validator(mode="after")
    def _inside_the_week(self) -> Self:
        """Require a Monday start and every session and commitment inside the week.

        Returns:
            The plan, unchanged.

        Raises:
            ValueError: The week does not start on a Monday, or something is outside it.
        """
        if WEEKDAY_ORDER[self.week_start.weekday()] is not Weekday.MONDAY:
            raise ValueError("a week starts on a Monday")
        days = week_days(self.week_start)
        planned_days = [s.day for s in self.sessions] + [c.day for c in self.commitments]
        outside = [day for day in planned_days if day not in days]
        if outside:
            raise ValueError(f"sessions or commitments outside the week: {outside}")
        return self

    def days(self) -> list[dt.date]:
        """List the days of the week.

        Returns:
            Monday to Sunday.
        """
        return week_days(self.week_start)

    def from_day(self, first: dt.date) -> WeekPlan:
        """Keep what the plan holds from a day on, the days before being past.

        Args:
            first: First day kept.

        Returns:
            The same week with only the sessions and commitments of that day and after.
        """
        return self.model_copy(
            update={
                "sessions": [s for s in self.sessions if s.day >= first],
                "commitments": [c for c in self.commitments if c.day >= first],
            }
        )


def week_days(week_start: dt.date) -> list[dt.date]:
    """List the days of a week.

    Args:
        week_start: Its Monday.

    Returns:
        Monday to Sunday.
    """
    return [week_start + dt.timedelta(days=n) for n in range(DAYS_IN_WEEK)]


def week_start_of(day: dt.date) -> dt.date:
    """Find the Monday of a day's week.

    Args:
        day: Any day.

    Returns:
        The Monday on or before it.
    """
    return day - dt.timedelta(days=day.weekday())


def commitments_on(
    constraints: AthleteConstraints, days: Sequence[dt.date]
) -> list[PlannedCommitment]:
    """Place the athlete's fixed commitments on the given days.

    Args:
        constraints: The athlete's constraints.
        days: The days to cover.

    Returns:
        Weekly commitments on their weekdays, except skipped dates, then dated ones,
        each in day order.
    """
    weekly = [
        PlannedCommitment(
            name=c.name,
            kind=c.kind,
            sport=c.sport,
            day=day,
            start=c.start,
            duration_minutes=c.duration_minutes,
            intensity=c.intensity,
        )
        for c in constraints.weekly_commitments
        for day in days
        if WEEKDAY_ORDER[day.weekday()] in c.weekdays and day not in c.skipped_dates
    ]
    dated = [
        PlannedCommitment(
            name=c.name,
            kind=c.kind,
            sport=c.sport,
            day=c.date,
            start=c.start,
            duration_minutes=c.duration_minutes,
            intensity=c.intensity,
        )
        for c in constraints.dated_commitments
        if c.date in days
    ]
    return sorted([*weekly, *dated], key=lambda c: c.day)
