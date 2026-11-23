"""Keeps personal identifiers out of what is sent to external services.

The identifiers (name, birth date, home town...) are personal, so they live in a file
under `private/`, never in the repository.

Matching ignores case and accents, whatever the Unicode form of the text, and accepts any
punctuation or spacing between the words of an identifier ("Jean-Pierre", "jean pierre",
"JEANPIERRE"). It only matches whole words, so a short identifier never hits the inside
of another word, and a name glued to digits ("Camille85") is not matched. Different
written forms, such as a date written "12/03/1985" or
"12 mars 1985", are different identifiers and must each be listed.
"""

import re
import unicodedata
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, ValidationError, field_validator

from mycoach.errors import ConfigurationError, PersonalDataLeakError

REDACTION_MARK = "[redacted]"
"""Text that replaces an identifier in an outgoing message."""

MIN_IDENTIFIER_LENGTH = 2
"""Fewest letters or digits in an identifier. One character would redact far too much."""

WORD = re.compile(r"[^\W_]+")
"""A run of letters or digits."""

INVISIBLE_FORMAT = "Cf"
"""Unicode category of invisible format characters, which can hide inside a word."""

BETWEEN_WORDS = r"[\W_]*"
"""Any punctuation or spacing, or none, between the words of an identifier."""


def _fold(char: str) -> str:
    """Reduce one character to its case-insensitive form without accents.

    Args:
        char: One character of the original text.

    Returns:
        Zero, one or several characters. A combining accent or an invisible format
        character (soft hyphen, zero-width space) folds to nothing.
    """
    decomposed = unicodedata.normalize("NFKD", char)
    return "".join(
        part
        for part in decomposed
        if not unicodedata.combining(part) and unicodedata.category(part) != INVISIBLE_FORMAT
    ).casefold()


def _fold_text(text: str) -> tuple[str, list[int]]:
    """Fold a text, keeping the original position of each folded character.

    Args:
        text: Original text.

    Returns:
        The folded text, and for each of its characters the index in the original text.
    """
    folded: list[str] = []
    positions: list[int] = []
    for index, char in enumerate(text):
        for part in _fold(char):
            folded.append(part)
            positions.append(index)
    return "".join(folded), positions


def _words(identifier: str) -> list[str]:
    """Split an identifier into its folded words.

    Args:
        identifier: Identifier as listed.

    Returns:
        Its runs of letters or digits, folded.
    """
    return WORD.findall(_fold_text(identifier)[0])


class PersonalIdentifiers(BaseModel):
    """Strings that must never reach an external service."""

    model_config = ConfigDict(frozen=True)

    identifiers: tuple[str, ...] = Field(min_length=1)
    _pattern: re.Pattern[str] = PrivateAttr()

    @field_validator("identifiers")
    @classmethod
    def _long_enough(cls, identifiers: tuple[str, ...]) -> tuple[str, ...]:
        """Reject identifiers too short to match safely.

        Args:
            identifiers: Identifiers as listed.

        Returns:
            The identifiers, unchanged.

        Raises:
            ValueError: An identifier has too few letters or digits. It is not quoted.
        """
        if any(len("".join(_words(value))) < MIN_IDENTIFIER_LENGTH for value in identifiers):
            raise ValueError(f"needs at least {MIN_IDENTIFIER_LENGTH} letters or digits")
        return identifiers

    def model_post_init(self, _: object) -> None:
        """Compile one pattern over the folded identifiers, longest first."""
        alternatives = sorted(
            {
                BETWEEN_WORDS.join(re.escape(word) for word in _words(value))
                for value in self.identifiers
            },
            key=len,
            reverse=True,
        )
        self._pattern = re.compile(rf"(?<![^\W_])(?:{'|'.join(alternatives)})(?![^\W_])")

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
        return loaded

    def redact(self, text: str) -> str:
        """Replace every identifier in a text.

        Args:
            text: Text about to be sent.

        Returns:
            The text with each identifier replaced by `REDACTION_MARK`.
        """
        folded, positions = _fold_text(text)
        redacted = text
        for match in reversed(list(self._pattern.finditer(folded))):
            start = positions[match.start()]
            end = positions[match.end() - 1] + 1
            while end < len(text) and not _fold(text[end]):
                end += 1
            redacted = redacted[:start] + REDACTION_MARK + redacted[end:]
        return redacted

    def ensure_absent(self, text: str) -> None:
        """Check that a text carries no identifier, redaction marks aside.

        Args:
            text: Text about to be sent.

        Raises:
            PersonalDataLeakError: An identifier was found. The message does not repeat it.
        """
        folded, _ = _fold_text(text.replace(REDACTION_MARK, " "))
        if self._pattern.search(folded):
            raise PersonalDataLeakError("An outgoing payload contains a personal identifier")
