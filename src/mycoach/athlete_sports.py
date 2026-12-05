"""The sports the athlete practises: the role of each in the season, and a level for each goal.

Read from a private file the Profile section of the profile page writes. A sport not
listed is not said: the planner reads only what the athlete gave. A level is given for a
goal sport only, since it is what the plan builds toward.
"""

from enum import StrEnum
from pathlib import Path
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from mycoach.errors import ConfigurationError
from mycoach.facts import Sport

SPORTS_VERSION: Final[Literal[1]] = 1
"""Version of the sports file."""


class SportRole(StrEnum):
    """What a sport is in the athlete's season."""

    GOAL = "goal"
    CROSS_TRAINING = "cross_training"
    FIXED_COMMITMENT = "fixed_commitment"
    SOCIAL = "social"
    NOT_PRACTISED = "not_practised"


class SportLevel(StrEnum):
    """How experienced the athlete is in a goal sport."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class SportProfile(BaseModel):
    """One sport, its role, and the athlete's level when it is a goal.

    Attributes:
        sport: The sport.
        role: Its role in the season.
        level: The athlete's level, given for a goal sport and only for one.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    sport: Sport
    role: SportRole
    level: SportLevel | None

    @model_validator(mode="after")
    def _level_of_a_goal(self) -> Self:
        """Refuse a goal sport without a level, and a level on any other sport.

        Returns:
            The sport, unchanged.

        Raises:
            ValueError: The level and the role disagree.
        """
        is_goal = self.role is SportRole.GOAL
        if is_goal and self.level is None:
            raise ValueError("level: a goal sport needs a level")
        if not is_goal and self.level is not None:
            raise ValueError("level: only a goal sport has a level")
        return self


class SportsEdit(BaseModel):
    """The sports of the Profile section, as the athlete saves them.

    Attributes:
        sports: Each sport said, once.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    sports: list[SportProfile]

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        """Refuse a sport listed twice.

        Returns:
            The sports, unchanged.

        Raises:
            ValueError: A sport is listed twice.
        """
        listed = [entry.sport for entry in self.sports]
        if len(set(listed)) != len(listed):
            raise ValueError("sports: a sport is listed twice")
        return self


class AthleteSports(SportsEdit):
    """The sports file.

    Attributes:
        schema_version: Version of the file format.
    """

    schema_version: Literal[1]

    @classmethod
    def load(cls, path: Path) -> AthleteSports | None:
        """Read the sports file, if the athlete saved one.

        Args:
            path: The athlete's private JSON file.

        Returns:
            The sports, or None when the file does not exist.

        Raises:
            ConfigurationError: The file exists but cannot be read or is invalid.
        """
        if not path.is_file():
            return None
        try:
            return cls.model_validate_json(path.read_bytes())
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Unreadable sports file {path.name}") from error


def sports_of(edit: SportsEdit) -> AthleteSports:
    """Give the sports file as the Profile section saves it, in the order of the sports.

    Args:
        edit: The sports saved.

    Returns:
        The sports file.
    """
    order = list(Sport)
    return AthleteSports(
        schema_version=SPORTS_VERSION,
        sports=sorted(edit.sports, key=lambda entry: order.index(entry.sport)),
    )
