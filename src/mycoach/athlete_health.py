"""The body areas at risk the athlete records: the history of each and its current status.

Read from a private file the Health section of the profile page writes. It is no medical
record: each area says what happened in the athlete's words, how it is now, and when it
last flared up, so the coach keeps its prevention and its caution on it.
"""

import datetime as dt
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError, model_validator

from mycoach.errors import ConfigurationError

HEALTH_VERSION: Final[Literal[1]] = 1
"""Version of the health file."""

HISTORY_MAX_LENGTH = 200
"""Longest history of an area, in characters: a line, never a medical record."""


class BodyArea(StrEnum):
    """A body area the athlete may record as at risk."""

    FOOT = "foot"
    ANKLE = "ankle"
    ACHILLES_TENDON = "achilles_tendon"
    CALF = "calf"
    SHIN = "shin"
    KNEE = "knee"
    HAMSTRING = "hamstring"
    QUADRICEPS = "quadriceps"
    HIP = "hip"
    LOWER_BACK = "lower_back"
    SHOULDER = "shoulder"
    ELBOW = "elbow"
    WRIST = "wrist"
    NECK = "neck"


class HealthStatus(StrEnum):
    """How a body area at risk is now."""

    FINE = "fine"
    TO_WATCH = "to_watch"
    PAINFUL = "painful"


class RiskArea(BaseModel):
    """One body area at risk.

    Attributes:
        area: The body area.
        history: What happened to it, in the athlete's words, such as "recurrent sprains".
        status: How it is now.
        last_episode: The day it last flared up, None when not said.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    area: BodyArea
    history: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=HISTORY_MAX_LENGTH),
    ]
    status: HealthStatus
    last_episode: dt.date | None


class HealthEdit(BaseModel):
    """The Health section as the athlete saves it.

    Attributes:
        areas: Each body area at risk, once.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    areas: list[RiskArea]

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        """Refuse a body area listed twice.

        Returns:
            The section, unchanged.

        Raises:
            ValueError: An area is listed twice.
        """
        listed = [entry.area for entry in self.areas]
        if len(set(listed)) != len(listed):
            raise ValueError("areas: a body area is listed twice")
        return self

    def episodes_after(self, today: dt.date) -> list[str]:
        """Name the areas whose last episode is said after today.

        Args:
            today: The athlete's today.

        Returns:
            The field of each, such as `areas.1.last_episode`, in the order of the section.
        """
        return [
            f"areas.{index}.last_episode"
            for index, entry in enumerate(self.areas)
            if entry.last_episode is not None and entry.last_episode > today
        ]


class AthleteHealth(HealthEdit):
    """The health file.

    Attributes:
        schema_version: Version of the file format.
    """

    schema_version: Literal[1]

    @classmethod
    def load(cls, path: Path) -> AthleteHealth | None:
        """Read the health file, if the athlete saved one.

        Args:
            path: The athlete's private JSON file.

        Returns:
            The areas, or None when the file does not exist.

        Raises:
            ConfigurationError: The file exists but cannot be read or is invalid.
        """
        if not path.is_file():
            return None
        try:
            return cls.model_validate_json(path.read_bytes())
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Unreadable health file {path.name}") from error


def health_of(edit: HealthEdit) -> AthleteHealth:
    """Give the health file as the Health section saves it, in the order of the body areas.

    Args:
        edit: The section saved.

    Returns:
        The health file.
    """
    order = list(BodyArea)
    return AthleteHealth(
        schema_version=HEALTH_VERSION,
        areas=sorted(edit.areas, key=lambda entry: order.index(entry.area)),
    )
