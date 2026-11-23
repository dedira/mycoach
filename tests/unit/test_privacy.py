"""Unit tests for keeping personal identifiers out of outgoing payloads."""

from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError, PersonalDataLeakError
from mycoach.privacy import REDACTION_MARK, PersonalIdentifiers

IDENTIFIERS = PersonalIdentifiers(identifiers=("Camille Martin", "Camille", "Lyon"))
"""Invented identifiers."""


def test_redact_replaces_every_identifier_without_case() -> None:
    """Each identifier is replaced, whatever its case, longest first."""
    redacted = IDENTIFIERS.redact("camille martin court à LYON avec Camille")

    assert redacted == f"{REDACTION_MARK} court à {REDACTION_MARK} avec {REDACTION_MARK}"


def test_ensure_absent_accepts_clean_text() -> None:
    """A text without identifier passes."""
    IDENTIFIERS.ensure_absent("Sortie VTT demain, environ trois heures.")


def test_ensure_absent_rejects_text_with_identifier_without_repeating_it() -> None:
    """A leak is reported without copying the identifier into the error."""
    with pytest.raises(PersonalDataLeakError) as raised:
        IDENTIFIERS.ensure_absent("Bonjour Camille")

    assert "Camille" not in str(raised.value)


def test_load_reads_a_valid_file(tmp_path: Path) -> None:
    """The identifiers file is read and validated."""
    path = tmp_path / "identifiers.json"
    path.write_text('{"identifiers": ["Camille", "Lyon"]}', encoding="utf-8")

    assert PersonalIdentifiers.load(path).identifiers == ("Camille", "Lyon")


@pytest.mark.parametrize(
    "content",
    ['{"identifiers": []}', '{"identifiers": ["C"]}', '{"names": ["Camille"]}', "not json"],
)
def test_load_rejects_an_invalid_file(tmp_path: Path, content: str) -> None:
    """An empty, too short, misnamed or malformed file is a configuration error."""
    path = tmp_path / "identifiers.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigurationError):
        PersonalIdentifiers.load(path)


def test_load_rejects_a_missing_file(tmp_path: Path) -> None:
    """No file means no protection, so it is an error, not an empty list."""
    with pytest.raises(ConfigurationError):
        PersonalIdentifiers.load(tmp_path / "missing.json")
