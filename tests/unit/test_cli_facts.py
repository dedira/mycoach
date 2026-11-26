"""Unit tests for the error path of the `mycoach-facts` command."""

from datetime import date
from pathlib import Path

import pytest

from mycoach.application.settings import DATA_DIR_ENV
from mycoach.cli.facts import Action, main
from mycoach.cli.settings import EXIT_ERROR
from mycoach.facts import UnavailabilityFact
from mycoach.journal import FACTS_FILE, JOURNAL_DIR, REMOVED_FACTS_FILE, LocalJournal
from mycoach.write_lock import WriteLock


def test_bad_reference_fails_and_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A reference naming nothing exits with an error and leaves the journal as it was."""
    monkeypatch.setenv(DATA_DIR_ENV, str(tmp_path))
    LocalJournal(tmp_path, WriteLock(tmp_path)).record_facts(
        [UnavailabilityFact(message_id="aaaa1111", day=date(2030, 1, 1))]
    )
    before = (tmp_path / JOURNAL_DIR / FACTS_FILE).read_text(encoding="utf-8")

    assert main([Action.REMOVE, "aaaa1111/1", "zzzz"]) == EXIT_ERROR

    assert capsys.readouterr().err.startswith("error: ")
    assert (tmp_path / JOURNAL_DIR / FACTS_FILE).read_text(encoding="utf-8") == before
    assert not (tmp_path / JOURNAL_DIR / REMOVED_FACTS_FILE).exists()
