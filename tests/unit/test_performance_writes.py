"""Tests of the Performance save when the training references cannot be written."""

import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from mycoach.application import performance_writes
from mycoach.application.performance_writes import save_performance
from mycoach.application.settings import HEART_RATE_ENV, REFERENCES_ENV
from mycoach.errors import ConfigurationError
from mycoach.profile_edits import PerformanceEdit
from mycoach.write_lock import WriteLock

HEART_RATE_CRLF = (
    b'{\r\n  "max_bpm": 190,\r\n  "resting_bpm": 50,\r\n  "coefficient_set": "male"\r\n}\r\n'
)
"""Invented heart rate file written with Windows line endings, which a save keeps."""

REFERENCES_REFUSED = "training-references.json cannot be written"
"""What the training references write says when it fails."""

SAVED = PerformanceEdit.model_validate(
    {
        "max_heart_rate": {"bpm": 185, "tested_on": "2025-03-01"},
        "resting_heart_rate": {"bpm": 48, "tested_on": "2025-03-01"},
        "lactate_threshold_heart_rate": None,
        "coefficient_set": "male",
        "threshold_power": {"watts": 250, "tested_on": "2025-03-01"},
        "maximal_aerobic_speed": None,
    }
)
"""Invented Performance section saved, with other heart rates than the file's."""


@pytest.fixture
def heart_rate_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the section at an invented heart rate file and training references.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        The heart rate file.
    """
    beats = tmp_path / "heart_rate.json"
    beats.write_bytes(HEART_RATE_CRLF)
    references = tmp_path / "training-references.json"
    references.write_text('{"ftp_w": 230}\n', encoding="utf-8")
    monkeypatch.setenv(HEART_RATE_ENV, str(beats))
    monkeypatch.setenv(REFERENCES_ENV, str(references))
    monkeypatch.setattr(performance_writes, "write_lock", lambda: WriteLock(tmp_path / "data"))
    monkeypatch.setattr(performance_writes, "write_object", _refuse)
    return beats


def _refuse(path: Path, *_: object) -> None:
    """Fail as a full disk fails a write of the training references.

    Args:
        path: The file written.
        *_: What would be written.

    Raises:
        ConfigurationError: Always.
    """
    raise ConfigurationError(f"{path.name} cannot be written")


def _fails_after(calls: int, write: Callable[[Path, str | None], None]) -> Callable[..., None]:
    """Let a write through a number of times, then fail it.

    Args:
        calls: How many writes go through.
        write: The real write.

    Returns:
        The write, failing past the number.
    """
    done: list[Path] = []

    def written(path: Path, text: str | None) -> None:
        """Write, or fail once the writes let through are spent.

        Args:
            path: The file.
            text: What it holds, None to remove it.

        Raises:
            ConfigurationError: The writes let through are spent.
        """
        if len(done) >= calls:
            raise ConfigurationError(f"{path.name} cannot be put back")
        done.append(path)
        write(path, text)

    return written


def test_a_failed_save_puts_the_heart_rate_file_back_byte_for_byte(
    heart_rate_file: Path,
) -> None:
    """The heart rate written first comes back with its line endings when the rest fails."""
    with pytest.raises(ConfigurationError, match=REFERENCES_REFUSED):
        save_performance(SAVED)

    assert heart_rate_file.read_bytes() == HEART_RATE_CRLF


def test_a_heart_rate_file_that_cannot_be_put_back_is_logged(
    heart_rate_file: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The error of the training references is the one raised; the second failure is logged."""
    monkeypatch.setattr(
        performance_writes,
        "_write_heart_rate",
        _fails_after(1, performance_writes._write_heart_rate),  # noqa: SLF001
    )

    with (
        caplog.at_level(logging.ERROR),
        pytest.raises(ConfigurationError, match=REFERENCES_REFUSED),
    ):
        save_performance(SAVED)

    assert f"{heart_rate_file.name} could not be put back" in caplog.text
