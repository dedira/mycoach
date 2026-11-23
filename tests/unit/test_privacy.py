"""Unit tests for keeping personal identifiers out of outgoing payloads."""

import unicodedata
from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.errors import ConfigurationError, PersonalDataLeakError
from mycoach.privacy import REDACTION_MARK, PersonalIdentifiers

IDENTIFIERS = PersonalIdentifiers(
    identifiers=("Hélène Martin", "Hélène", "Jean-Pierre", "1985-03-12", "Ed", "Lyon")
)
"""Invented identifiers."""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("hélène martin court", f"{REDACTION_MARK} court"),
        ("HELENE court", f"{REDACTION_MARK} court"),
        (unicodedata.normalize("NFD", "Hélène court"), f"{REDACTION_MARK} court"),
        ("jean pierre et JEANPIERRE", f"{REDACTION_MARK} et {REDACTION_MARK}"),
        ("né le 1985/03/12", f"né le {REDACTION_MARK}"),
        ("à Lyon, pas Lyonnais", f"à {REDACTION_MARK}, pas Lyonnais"),
        ("speed and Ed", f"speed and {REDACTION_MARK}"),
        ("He\u00adlène et Ly\u200bon", f"{REDACTION_MARK} et {REDACTION_MARK}"),
    ],
)
def test_redact_matches_variants_of_whole_words(text: str, expected: str) -> None:
    """Case, accents, Unicode form and separators do not matter; word parts are kept."""
    assert IDENTIFIERS.redact(text) == expected


def test_a_redacted_text_passes_the_check() -> None:
    """The redaction mark itself never counts as an identifier."""
    IDENTIFIERS.ensure_absent(IDENTIFIERS.redact("Ed et Hélène, speed"))


def test_ensure_absent_rejects_text_with_identifier_without_repeating_it() -> None:
    """A leak is reported without copying the identifier into the error."""
    with pytest.raises(PersonalDataLeakError) as raised:
        IDENTIFIERS.ensure_absent("Bonjour Helene")

    assert "elene" not in str(raised.value)


@pytest.mark.parametrize("identifiers", [(), ("C",), ("--",)])
def test_too_short_identifiers_are_rejected(identifiers: tuple[str, ...]) -> None:
    """An empty list, or an identifier with fewer than two letters or digits, is refused."""
    with pytest.raises(ValidationError):
        PersonalIdentifiers(identifiers=identifiers)


def test_load_reads_a_valid_file(tmp_path: Path) -> None:
    """The identifiers file is read and validated."""
    path = tmp_path / "identifiers.json"
    path.write_text('{"identifiers": ["Camille", "Lyon"]}', encoding="utf-8")

    assert PersonalIdentifiers.load(path).identifiers == ("Camille", "Lyon")


@pytest.mark.parametrize(
    "content",
    ['{"identifiers": []}', '{"identifiers": ["C"]}', '{"names": ["Camille"]}', "not json"],
)
def test_load_rejects_an_invalid_file_without_quoting_it(tmp_path: Path, content: str) -> None:
    """An empty, too short, misnamed or malformed file is a configuration error."""
    path = tmp_path / "identifiers.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigurationError) as raised:
        PersonalIdentifiers.load(path)
    assert "Camille" not in str(raised.value)


def test_load_rejects_a_missing_file(tmp_path: Path) -> None:
    """No file means no protection, so it is an error, not an empty list."""
    with pytest.raises(ConfigurationError):
        PersonalIdentifiers.load(tmp_path / "missing.json")
