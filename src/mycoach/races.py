"""The athlete's target races, read from a private file."""

import datetime as dt
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveFloat,
    ValidationError,
)

from mycoach.clock import ClockTime
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import ConfigurationError
from mycoach.facts import Sport


class RacePriority(StrEnum):
    """How much a race matters: A races are the season's peaks."""

    A = "A"
    B = "B"
    C = "C"


class TargetRace(BaseModel):
    """One race of the season.

    Attributes:
        name: The athlete's name for it.
        sport: Its sport, such as trail_running.
        date: Race day.
        start: Start time, None when not known.
        distance_km: Distance.
        climb_m: Total climbing, None when not known.
        priority: How much it matters.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    sport: Sport
    date: dt.date
    start: ClockTime | None
    distance_km: PositiveFloat
    climb_m: NonNegativeInt | None
    priority: RacePriority

    @property
    def is_peak(self) -> bool:
        """Tell whether the season peaks for this race.

        Returns:
            True for an A race.
        """
        return self.priority is RacePriority.A

    def days_until(self, today: dt.date) -> int:
        """Count the days from today to race day.

        Args:
            today: The athlete's current date.

        Returns:
            Days left, 0 on race day, negative once the race is past.
        """
        return (self.date - today).days

    def weeks_until(self, today: dt.date) -> int:
        """Count the whole weeks from today to race day.

        Args:
            today: The athlete's current date.

        Returns:
            Whole weeks left, negative once the race is past.
        """
        return self.days_until(today) // DAYS_IN_WEEK


class TargetRaces(BaseModel):
    """The races the season is planned for.

    Attributes:
        schema_version: Version of the file format.
        races: The races; none once the athlete removed the last one, when the season
            has no phases.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1]
    races: list[TargetRace]

    @classmethod
    def load(cls, path: Path) -> Self:
        """Read and validate the races file.

        Args:
            path: The athlete's private JSON file.

        Returns:
            The races.

        Raises:
            ConfigurationError: The file is missing, is not JSON or does not match.
        """
        try:
            return cls.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Invalid races file {path}: {error}") from error

    def upcoming(self, today: dt.date) -> list[TargetRace]:
        """List the races still to come, soonest first.

        Args:
            today: The athlete's current date.

        Returns:
            The races on or after today.
        """
        return sorted((r for r in self.races if r.date >= today), key=lambda r: r.date)
