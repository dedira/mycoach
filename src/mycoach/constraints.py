"""The athlete's weekly constraints: fixed commitments, availability, facilities.

Read from a private file the athlete fills, validated into typed records. A value the
athlete did not give stays None: the planner asks for it instead of guessing.
"""

import datetime as dt
import re
from datetime import time
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    ValidationError,
    field_validator,
)

from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity, Sport

CONSTRAINTS_SCHEMA_VERSION = 1
"""Version of the constraints file format this code reads."""

CLOCK_TIME = re.compile(r"(?P<hour>[01]?\d|2[0-3])[:h](?P<minute>[0-5]\d)")
"""A time of day as athletes write it: "20:45" or "20h45"."""


class Slot(StrEnum):
    """Part of the day when the athlete can train."""

    MORNING = "morning"
    MIDDAY = "midday"
    EVENING = "evening"


class HillAccess(StrEnum):
    """How often the athlete can reach hills to train climbing and descents."""

    DAILY = "daily"
    WEEKEND = "weekend"
    NONE = "none"


class PoolLength(StrEnum):
    """Length of the pool the athlete swims in, in metres."""

    SHORT = "25"
    LONG = "50"


def _clock_time(value: object) -> object:
    """Read a time written "20:45" or "20h45", and let anything else fail validation.

    Args:
        value: The raw value.

    Returns:
        The time, or the value unchanged when it is not text.

    Raises:
        ValueError: Text that is not a time of day.
    """
    if not isinstance(value, str):
        return value
    match = CLOCK_TIME.fullmatch(value.strip())
    if match is None:
        raise ValueError(f"{value!r} is not a time such as 20:45")
    return time(int(match["hour"]), int(match["minute"]))


class WeeklyCommitment(BaseModel):
    """A session that happens every week at a fixed time, such as a team practice.

    Attributes:
        name: The athlete's name for it.
        sport: Its sport.
        weekdays: Days it happens, at least one.
        start: Start time, None when not given.
        duration_minutes: Usual duration, None when not given.
        intensity: Usual intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    sport: Sport
    weekdays: list[Weekday] = Field(min_length=1)
    start: time | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None = None

    _read_start = field_validator("start", mode="before")(_clock_time)


class DatedCommitment(BaseModel):
    """A session on one date, such as a match.

    Attributes:
        name: The athlete's name for it.
        sport: Its sport.
        date: Its date.
        start: Start time, None when not given.
        duration_minutes: Expected duration, None when not given.
        intensity: Expected intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    sport: Sport
    date: dt.date
    start: time | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None = None

    _read_start = field_validator("start", mode="before")(_clock_time)


class DayAvailability(BaseModel):
    """What the athlete usually has on one weekday, besides fixed commitments.

    Attributes:
        minutes: Training time available, None when not given, 0 for none.
        slots: Parts of the day when it is possible.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    minutes: NonNegativeInt | None
    slots: list[Slot]


class Availability(BaseModel):
    """The usual availability of each weekday."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    monday: DayAvailability
    tuesday: DayAvailability
    wednesday: DayAvailability
    thursday: DayAvailability
    friday: DayAvailability
    saturday: DayAvailability
    sunday: DayAvailability

    def of(self, weekday: Weekday) -> DayAvailability:
        """Find the availability of one weekday.

        Args:
            weekday: The day.

        Returns:
            Its availability.
        """
        day: DayAvailability = getattr(self, weekday.value)
        return day


class Pool(BaseModel):
    """Swimming outside fixed commitments.

    Attributes:
        weekdays: Days the athlete can swim.
        length_m: Pool length, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weekdays: list[Weekday]
    length_m: PoolLength | None

    @field_validator("length_m", mode="before")
    @classmethod
    def _length_as_text(cls, value: object) -> object:
        """Accept the length written as a number, such as 25.

        Args:
            value: The raw value.

        Returns:
            The value as text when it is a number.
        """
        return str(value) if isinstance(value, int) else value


class Hills(BaseModel):
    """Access to climbing and descents.

    Attributes:
        climb_m_per_session: Climbing reachable in one session near home, None when
            not given.
        access: How often hills are reachable, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    climb_m_per_session: NonNegativeInt | None
    access: HillAccess | None


class Facilities(BaseModel):
    """Equipment and places the athlete can use, None when not given.

    Attributes:
        indoor_trainer: An indoor bike trainer at hand.
        treadmill: A treadmill at hand.
        pool: Swimming outside fixed commitments.
        hills: Access to climbing and descents.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    indoor_trainer: bool | None
    treadmill: bool | None
    pool: Pool
    hills: Hills


class Preferences(BaseModel):
    """Where the athlete prefers some sessions.

    Attributes:
        long_run_weekdays: Preferred days for the long run.
        rest_weekdays: Preferred rest days.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    long_run_weekdays: list[Weekday]
    rest_weekdays: list[Weekday]


class AthleteConstraints(BaseModel):
    """Everything the planner must respect in a week.

    Attributes:
        schema_version: Version of the file format.
        weekly_commitments: Sessions fixed every week.
        dated_commitments: Sessions fixed on a date.
        availability: Usual availability per weekday.
        facilities: Equipment and places.
        preferences: Preferred days.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1]
    weekly_commitments: list[WeeklyCommitment]
    dated_commitments: list[DatedCommitment]
    availability: Availability
    facilities: Facilities
    preferences: Preferences

    @classmethod
    def load(cls, path: Path) -> Self:
        """Read and validate the constraints file.

        Args:
            path: The athlete's private JSON file.

        Returns:
            The constraints.

        Raises:
            ConfigurationError: The file is missing, is not JSON or does not match.
        """
        try:
            return cls.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Invalid constraints file {path}: {error}") from error

    def unknown_availability(self) -> list[Weekday]:
        """List the weekdays whose available minutes the athlete has not given.

        Returns:
            Those weekdays, Monday first.
        """
        return [day for day in WEEKDAY_ORDER if self.availability.of(day).minutes is None]
