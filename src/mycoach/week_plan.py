"""A week of training as the coach plans it: one record per session, Monday to Sunday.

The plan carries no load figure: zones, durations and distances are planned, and the
code derives efforts and checks the plan against the coaching rules.
"""

import datetime as dt
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    model_validator,
)

from mycoach.constraints import CommitmentKind
from mycoach.days import DAYS_IN_WEEK
from mycoach.facts import Sport
from mycoach.planning_rules import Zone


class PlannedSession(BaseModel):
    """One planned session.

    Attributes:
        day: Its day.
        sport: Its sport.
        title: Short name, such as "Long run".
        purpose: Why it is in the week.
        zone: Main zone of the 7-zone table.
        duration_minutes: Planned duration.
        distance_km: Planned distance, required for running and trail running.
        is_key: True for a session the week is built around.
        commitment: Kind of the fixed commitment it stands for, None for a coached
            session.
        description: Structure, targets in the athlete's references and a feel cue.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    day: dt.date
    sport: Sport
    title: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    zone: Zone
    duration_minutes: PositiveInt
    distance_km: PositiveFloat | None
    is_key: bool
    commitment: CommitmentKind | None
    description: str = Field(min_length=1)

    @model_validator(mode="after")
    def _runs_have_a_distance(self) -> Self:
        """Require a distance for a run, so its length can be checked.

        Returns:
            The session, unchanged.

        Raises:
            ValueError: A run has no distance.
        """
        is_run = self.sport in (Sport.RUNNING, Sport.TRAIL_RUNNING)
        if is_run and self.distance_km is None:
            raise ValueError("a run needs a planned distance")
        return self


class WeekPlan(BaseModel):
    """The sessions of one week, Monday to Sunday.

    Attributes:
        week_start: Monday of the week.
        sessions: Its sessions, in any order.
        rationale: The intent of the week, in a few sentences.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    week_start: dt.date
    sessions: list[PlannedSession]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _inside_the_week(self) -> Self:
        """Require a Monday start and every session inside the week.

        Returns:
            The plan, unchanged.

        Raises:
            ValueError: The week does not start on a Monday, or a session is outside it.
        """
        if self.week_start.weekday() != 0:
            raise ValueError("a week starts on a Monday")
        outside = [s.day for s in self.sessions if s.day not in self.days()]
        if outside:
            raise ValueError(f"sessions outside the week: {outside}")
        return self

    def days(self) -> list[dt.date]:
        """List the days of the week.

        Returns:
            Monday to Sunday.
        """
        return [self.week_start + dt.timedelta(days=n) for n in range(DAYS_IN_WEEK)]


def week_start_of(day: dt.date) -> dt.date:
    """Find the Monday of a day's week.

    Args:
        day: Any day.

    Returns:
        The Monday on or before it.
    """
    return day - dt.timedelta(days=day.weekday())
