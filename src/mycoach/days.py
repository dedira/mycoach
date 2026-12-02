"""Days as the athlete says them ("tomorrow", "on Saturday"), resolved to dates by code.

A language model only says which day the athlete meant, never the calendar date: the
date is computed here from today's date, so a calendar mistake cannot come from a model.
A day is an offset from today, a named weekday or a day of the month, one form only: the
model does not know today's date, so a weekday added to "yesterday" could only be a guess.
"""

from calendar import monthrange
from collections.abc import Iterator
from datetime import date, timedelta
from enum import IntEnum, StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

DAYS_IN_WEEK = 7
"""Days in a week, to step from one weekday to the same weekday."""

MAX_DAYS_AWAY = 365
"""Farthest offset accepted, in days: a training message talks about the past or the
coming year at most. A larger offset is a model error, sent back for repair."""


MONTHS_IN_YEAR = 12
"""Months in a year, to step from one month to the next."""

MONTHS_SEARCHED = 4 * MONTHS_IN_YEAR + 1
"""Months looked through to place a day of the month: four years and a month, so that
even a 29 February is found. Only that day can land beyond `MAX_DAYS_AWAY`, an accepted
exception."""

LEAP_YEAR = 2000
"""A leap year, to know the most days each month can have."""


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
    DAY_OF_MONTH = "day_of_month"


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


def _days_in_month(year: int, month: int) -> int:
    """Count the days of a month.

    Args:
        year: The year.
        month: The month number.

    Returns:
        Its number of days.
    """
    _, days = monthrange(year, month)
    return days


class DayOfMonth(BaseModel):
    """A day said by its number in the month, such as "on 19 November" or "on the 3rd".

    The model gives only the numbers the athlete said, never a year: the year, and the
    month when the athlete leaves it out, are found from today and the direction. Any
    other key is refused, like for `OffsetDay`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal[DayKind.DAY_OF_MONTH] = DayKind.DAY_OF_MONTH
    day_of_month: int = Field(ge=1, le=31, description="Day number said, 19 for 19 November.")
    month: int | None = Field(
        ge=1, le=MONTHS_IN_YEAR, description="Month number said, 11 for November, else null."
    )
    direction: Direction = Field(
        description="past for a day already gone, upcoming for one still to come."
    )

    @model_validator(mode="after")
    def _exists(self) -> Self:
        """Refuse a day the month never has, such as 31 November, so the model repairs it.

        Returns:
            The day, unchanged.

        Raises:
            ValueError: The month never has that many days.
        """
        if self.month is not None and self.day_of_month > _days_in_month(LEAP_YEAR, self.month):
            raise ValueError(f"month {self.month} has no day {self.day_of_month}")
        return self

    def resolve(self, today: date) -> date:
        """Compute the date the athlete meant.

        The day is the closest one with that number (and month, when said) on the side of
        the direction, today included: "on the 26th" said on the 26th is today. Validation
        guarantees one is found within `MONTHS_SEARCHED`, except a 29 February upcoming
        across a century year that is not leap, which no training message reaches.

        Args:
            today: The athlete's current date.

        Returns:
            The calendar date.
        """
        sign = DirectionSign[self.direction.name]
        return next(day for day in self._days(today, sign) if (day - today).days * sign >= 0)

    def _days(self, today: date, sign: int) -> Iterator[date]:
        """List the days that fit, month by month from today's month in one direction.

        Args:
            today: The athlete's current date.
            sign: Step in months, one month at a time.

        Yields:
            Each existing day with the said number, in a month that fits.
        """
        first = today.year * MONTHS_IN_YEAR + today.month - 1
        for step in range(MONTHS_SEARCHED):
            year, month_index = divmod(first + sign * step, MONTHS_IN_YEAR)
            month = month_index + 1
            fits = self.month in (None, month)
            if fits and self.day_of_month <= _days_in_month(year, month):
                yield date(year, month, self.day_of_month)


DayReference = OffsetDay | NamedWeekday | DayOfMonth
"""A day as the athlete referred to it, one way or another. A plain union, which the
model's JSON schema states as `anyOf`; the `kind` of each form tells them apart."""


class Slot(StrEnum):
    """Part of the day when the athlete can train."""

    MORNING = "morning"
    MIDDAY = "midday"
    AFTERNOON = "afternoon"
    EVENING = "evening"
