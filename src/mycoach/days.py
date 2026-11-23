"""Days as the athlete says them ("tomorrow", "on Saturday"), resolved to dates by code.

A language model only says which day the athlete meant, never the calendar date: the
date is computed here from today's date, so a calendar mistake cannot come from a model.
"""

from datetime import date, timedelta
from enum import IntEnum, StrEnum
from typing import Self, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mycoach.errors import ContradictoryDayError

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


class DayReference(BaseModel):
    """A day as the athlete referred to it, either as an offset or as a weekday."""

    model_config = ConfigDict(frozen=True)

    days_from_today: int | None = Field(
        ge=-MAX_DAYS_AWAY,
        le=MAX_DAYS_AWAY,
        description=(
            "Offset from today when the athlete gives one: 0 today, -1 yesterday, "
            "1 tomorrow, 2 in two days. Null when the athlete names a weekday instead."
        ),
    )
    weekday: Weekday | None = Field(
        description="Weekday named by the athlete, such as 'on Saturday'. Null otherwise."
    )
    direction: Direction | None = Field(
        description=(
            "For a weekday only: past for the last such day before today, upcoming for "
            "the next one after today. Null when days_from_today is given."
        )
    )

    @model_validator(mode="after")
    def _said_at_least_one_way(self) -> Self:
        """Require an offset, or a weekday with its direction, or both, in agreement.

        Returns:
            The reference, unchanged.

        Raises:
            ValueError: Neither is given, a weekday lacks its direction, or the offset
                points the other way than the direction.
        """
        has_offset = self.days_from_today is not None
        has_weekday = self.weekday is not None and self.direction is not None
        if not has_offset and not has_weekday:
            raise ValueError("give days_from_today, or weekday with direction")
        offset = self.days_from_today
        is_backwards = offset is not None and offset < 0 and self.direction is Direction.UPCOMING
        is_forwards = offset is not None and offset > 0 and self.direction is Direction.PAST
        if is_backwards or is_forwards:
            raise ValueError("days_from_today and direction point different ways")
        return self

    def resolve(self, today: date) -> date:
        """Compute the date the athlete meant.

        An offset wins, once checked against the weekday when both are given. A weekday
        alone is never today: "on Saturday" said on a Saturday is the next or the
        previous Saturday, depending on the direction. The validator guarantees that a
        reference without an offset has a weekday and a direction.

        Args:
            today: The athlete's current date.

        Returns:
            The calendar date.

        Raises:
            ContradictoryDayError: The offset and the weekday name different days. Unlike
                the other slips of the model, this is found only here, with today's
                date, after the answer was accepted: there is no repair attempt.
        """
        if self.days_from_today is not None:
            day = today + timedelta(days=self.days_from_today)
            if self.weekday is not None and WEEKDAY_ORDER[day.weekday()] != self.weekday:
                raise ContradictoryDayError(
                    f"{self.days_from_today} days from today is not a {self.weekday}"
                )
            return day
        weekday = cast(Weekday, self.weekday)
        sign = DirectionSign[cast(Direction, self.direction).name]
        gap = (WEEKDAY_ORDER.index(weekday) - today.weekday()) * sign % DAYS_IN_WEEK
        return today + timedelta(days=sign * (gap or DAYS_IN_WEEK))
