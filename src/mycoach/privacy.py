"""Keeps personal identifiers out of what is sent to external services.

The identifiers (name, birth date, home location...) are personal, so they live in a
file under `private/`, never in the repository.
"""

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mycoach.errors import ConfigurationError, PersonalDataLeakError

REDACTION_MARK = "[redacted]"
"""Text that replaces an identifier in an outgoing message."""

MIN_IDENTIFIER_LENGTH = 2
"""Shortest identifier accepted. A single character would redact far too much text."""


class PersonalIdentifiers(BaseModel):
    """Strings that must never reach an external service, compared without case."""

    model_config = ConfigDict(frozen=True)

    identifiers: tuple[str, ...] = Field(min_length=1)

    @classmethod
    def load(cls, path: Path) -> PersonalIdentifiers:
        """Read and validate the identifiers file.

        Args:
            path: JSON file shaped like `{"identifiers": ["...", "..."]}`.

        Returns:
            The identifiers.

        Raises:
            ConfigurationError: The file is missing or invalid. The message never quotes
                its content, and the validation detail is dropped for the same reason.
        """
        if not path.is_file():
            raise ConfigurationError(f"Personal identifiers file not found: {path}")
        try:
            loaded = cls.model_validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            raise ConfigurationError(
                f"Invalid personal identifiers file {path}: {error.error_count()} errors"
            ) from None
        too_short = [value for value in loaded.identifiers if len(value) < MIN_IDENTIFIER_LENGTH]
        if too_short:
            raise ConfigurationError(
                f"Personal identifiers must have at least {MIN_IDENTIFIER_LENGTH} characters"
            )
        return loaded

    def _pattern(self) -> re.Pattern[str]:
        """Build one case-insensitive pattern, longest identifiers first.

        Returns:
            The compiled pattern.
        """
        longest_first = sorted(self.identifiers, key=len, reverse=True)
        return re.compile("|".join(re.escape(value) for value in longest_first), re.IGNORECASE)

    def redact(self, text: str) -> str:
        """Replace every identifier in a text.

        Args:
            text: Text about to be sent.

        Returns:
            The text with each identifier replaced by `REDACTION_MARK`.
        """
        return self._pattern().sub(REDACTION_MARK, text)

    def ensure_absent(self, text: str) -> None:
        """Check that a text carries no identifier.

        Args:
            text: Text about to be sent.

        Raises:
            PersonalDataLeakError: An identifier was found. The message does not repeat it.
        """
        if self._pattern().search(text):
            raise PersonalDataLeakError("An outgoing payload contains a personal identifier")
