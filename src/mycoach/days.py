"""Days as the athlete says them ("tomorrow", "on Saturday"), resolved to dates by code.

A language model only says which day the athlete meant, never the calendar date: the
date is computed here from today's date, so a calendar mistake cannot come from a model.
A day is either an offset from today or a named weekday, never both: the model does not
know today's date, so a weekday added to "yesterday" could only be a guess.
"""

from datetime import date, timedelta
from enum import IntEnum, StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DAYS_IN_WEEK = 7
"""Days in a week, to step from one weekday to the same weekday."""

MAX_DAYS_AWAY = 365
"""Farthest offset accepted, in days: a training message talks about the past or the
coming year at most. A larger offset is a model error, sent back for repair."""


class Weekday(StrEnum):
    """A day of the week."""

    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


WEEKDAY_ORDER = tuple(Weekday)
"""Weekdays in the order of `date.weekday()`, Monday first."""


class Direction(StrEnum):
    """Whether a weekday is the one before today or the one after today."""

    PAST = "past"
    UPCOMING = "upcoming"


class DirectionSign(IntEnum):
    """Step in days, one week at a time, for each direction."""

    PAST = -1
    UPCOMING = 1


class DayKind(StrEnum):
    """How the athlete named a day."""

    OFFSET = "offset"
    WEEKDAY = "weekday"


class OffsetDay(BaseModel):
    """A day said relative to today: today, yesterday, tomorrow, in two days.

    Any other key is refused, so a weekday guessed next to an offset fails validation
    and goes back to the model instead of moving the day.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal[DayKind.OFFSET] = DayKind.OFFSET
    days_from_today: int = Field(
        ge=-MAX_DAYS_AWAY,
        le=MAX_DAYS_AWAY,
        description="0 today, -1 yesterday, 1 tomorrow, 2 in two days.",
    )

    def resolve(self, today: date) -> date:
        """Compute the date the athlete meant.

        Args:
            today: The athlete's current date.

        Returns:
            The calendar date.
        """
        return today + timedelta(days=self.days_from_today)


class NamedWeekday(BaseModel):
    """A day said by its weekday, such as "on Saturday" or "last Sunday".

    Any other key is refused, like for `OffsetDay`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal[DayKind.WEEKDAY] = DayKind.WEEKDAY
    weekday: Weekday = Field(description="Weekday named by the athlete.")
    direction: Direction = Field(
        description="past for the last such day before today, upcoming for the next one."
    )

    def resolve(self, today: date) -> date:
        """Compute the date the athlete meant.

        A weekday is never today: "on Saturday" said on a Saturday is the next or the
        previous Saturday, depending on the direction.

        Args:
            today: The athlete's current date.

        Returns:
            The calendar date.
        """
        sign = DirectionSign[self.direction.name]
        gap = (WEEKDAY_ORDER.index(self.weekday) - today.weekday()) * sign % DAYS_IN_WEEK
        return today + timedelta(days=sign * (gap or DAYS_IN_WEEK))


DayReference = OffsetDay | NamedWeekday
"""A day as the athlete referred to it, one way or the other. A plain union, which the
model's JSON schema states as `anyOf`; the `kind` of each form tells them apart."""
