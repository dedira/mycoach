"""The athlete's weekly constraints: fixed commitments, availability, facilities.

Read from a private file the athlete fills, validated into typed records. A value the
athlete did not give stays None, so the planner can ask for it instead of guessing.
Contradictions inside the file are refused.
"""

import datetime as dt
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    StrictBool,
    ValidationError,
    field_validator,
    model_validator,
)

from mycoach.clock import ClockTime
from mycoach.days import WEEKDAY_ORDER, Weekday
from mycoach.errors import ConfigurationError
from mycoach.facts import Intensity, Sport


class Slot(StrEnum):
    """Part of the day when the athlete can train."""

    MORNING = "morning"
    MIDDAY = "midday"
    AFTERNOON = "afternoon"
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


class CommitmentKind(StrEnum):
    """What a fixed commitment is, since some rules apply to matches only."""

    PRACTICE = "practice"
    MATCH = "match"
    OTHER = "other"


def _unique(days: list[Weekday]) -> list[Weekday]:
    """Refuse a weekday listed twice.

    Args:
        days: Weekdays as written.

    Returns:
        The weekdays, unchanged.

    Raises:
        ValueError: A weekday is repeated.
    """
    if len(set(days)) != len(days):
        raise ValueError("a weekday is listed twice")
    return days


class WeeklyCommitment(BaseModel):
    """A session that happens every week at a fixed time, such as a team practice.

    Attributes:
        name: The athlete's name for it.
        kind: Practice, match or other.
        sport: Its sport.
        weekdays: Days it happens, at least one, each once.
        start: Start time, None when not given.
        duration_minutes: Usual duration, None when not given.
        intensity: Usual intensity, None when not given.
        skipped_dates: Dates it does not happen, such as holidays.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    kind: CommitmentKind
    sport: Sport
    weekdays: list[Weekday] = Field(min_length=1)
    start: ClockTime | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None
    skipped_dates: list[dt.date]

    _unique_weekdays = field_validator("weekdays")(_unique)

    @model_validator(mode="after")
    def _skipped_on_its_days(self) -> Self:
        """Refuse a skipped date listed twice or not on one of the commitment's weekdays.

        Returns:
            The commitment, unchanged.

        Raises:
            ValueError: A skipped date repeats or falls on another weekday.
        """
        if len(set(self.skipped_dates)) != len(self.skipped_dates):
            raise ValueError("a skipped date is listed twice")
        off_days = [
            d for d in self.skipped_dates if WEEKDAY_ORDER[d.weekday()] not in self.weekdays
        ]
        if off_days:
            raise ValueError(f"skipped dates not on the commitment's weekdays: {off_days}")
        return self


class DatedCommitment(BaseModel):
    """A session on one date, such as a match.

    Attributes:
        name: The athlete's name for it.
        kind: Practice, match or other.
        sport: Its sport.
        date: Its date.
        start: Start time, None when not given.
        duration_minutes: Expected duration, None when not given.
        intensity: Expected intensity, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    kind: CommitmentKind
    sport: Sport
    date: dt.date
    start: ClockTime | None
    duration_minutes: PositiveInt | None
    intensity: Intensity | None


class DayAvailability(BaseModel):
    """What the athlete usually has on one weekday, fixed commitments not counted.

    Attributes:
        minutes: Training time available besides fixed commitments, None when not
            given, 0 for none.
        slots: Parts of the day when it is possible, empty when not given or for none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    minutes: NonNegativeInt | None
    slots: list[Slot]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        """Refuse slots on a day without time, and time without slots.

        Returns:
            The availability, unchanged.

        Raises:
            ValueError: Minutes and slots contradict each other, or a slot repeats.
        """
        if len(set(self.slots)) != len(self.slots):
            raise ValueError("a slot is listed twice")
        no_time_with_slots = self.minutes == 0 and bool(self.slots)
        time_without_slots = bool(self.minutes) and not self.slots
        if no_time_with_slots or time_without_slots:
            raise ValueError("give slots exactly when minutes are above 0")
        return self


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
        weekdays: Days the athlete can swim, each once.
        length_m: Pool length, None when not given.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weekdays: list[Weekday]
    length_m: PoolLength | None

    _unique_weekdays = field_validator("weekdays")(_unique)

    @field_validator("length_m", mode="before")
    @classmethod
    def _length_as_text(cls, value: object) -> object:
        """Accept the length written as a whole number, such as 25.

        Args:
            value: The raw value.

        Returns:
            The value as text when it is a whole number.
        """
        is_whole_number = isinstance(value, int) and not isinstance(value, bool)
        return str(value) if is_whole_number else value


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

    indoor_trainer: StrictBool | None
    treadmill: StrictBool | None
    pool: Pool
    hills: Hills


class Preferences(BaseModel):
    """Where the athlete prefers some sessions.

    Attributes:
        long_run_weekdays: Preferred days for the long run, each once.
        rest_weekdays: Preferred rest days, each once, none of them a long-run day.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    long_run_weekdays: list[Weekday]
    rest_weekdays: list[Weekday]

    _unique_weekdays = field_validator("long_run_weekdays", "rest_weekdays")(_unique)

    @model_validator(mode="after")
    def _apart(self) -> Self:
        """Refuse a day that is both a long-run day and a rest day.

        Returns:
            The preferences, unchanged.

        Raises:
            ValueError: A day is in both lists.
        """
        if set(self.long_run_weekdays) & set(self.rest_weekdays):
            raise ValueError("a day cannot be both a long-run day and a rest day")
        return self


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
