"""How the athlete likes the coach to talk to them: the length of its answers and its reasons.

Read from a private file the Interaction preferences section of the profile page writes,
and given to every model request whose text the athlete reads. The language of the
coach is not a preference here: it follows the athlete's messages until the web app
chooses one.
"""

from enum import StrEnum
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from mycoach.errors import ConfigurationError

INTERACTION_VERSION: Final[Literal[1]] = 1
"""Version of the interaction file."""


class AnswerLength(StrEnum):
    """How long the coach's text is."""

    SHORT = "short"
    DETAILED = "detailed"


class RationaleMode(StrEnum):
    """When the coach explains its choices at length."""

    ALWAYS = "always"
    ON_DEMAND = "on_demand"


class InteractionEdit(BaseModel):
    """The Interaction preferences section as the athlete saves it.

    Attributes:
        answer_length: How long the coach's text is.
        rationale: When the coach explains its choices at length.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    answer_length: AnswerLength
    rationale: RationaleMode


class AthleteInteraction(InteractionEdit):
    """The interaction file.

    Attributes:
        schema_version: Version of the file format.
    """

    schema_version: Literal[1]

    @classmethod
    def load(cls, path: Path) -> AthleteInteraction | None:
        """Read the interaction file, if the athlete saved one.

        Args:
            path: The athlete's private JSON file.

        Returns:
            The preferences, or None when the file does not exist.

        Raises:
            ConfigurationError: The file exists but cannot be read or is invalid.
        """
        if not path.is_file():
            return None
        try:
            return cls.model_validate_json(path.read_bytes())
        except (OSError, ValidationError) as error:
            raise ConfigurationError(f"Unreadable interaction file {path.name}") from error


def interaction_of(edit: InteractionEdit) -> AthleteInteraction:
    """Give the interaction file as the section saves it.

    Args:
        edit: The section saved.

    Returns:
        The interaction file.
    """
    return AthleteInteraction(schema_version=INTERACTION_VERSION, **edit.model_dump())


def preferences_of(interaction: AthleteInteraction | None) -> InteractionEdit | None:
    """Keep the preferences of the interaction file, without its version.

    Args:
        interaction: The file, None when not saved.

    Returns:
        The preferences, None when not saved.
    """
    if interaction is None:
        return None
    return InteractionEdit(answer_length=interaction.answer_length, rationale=interaction.rationale)
