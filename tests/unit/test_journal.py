"""Unit tests for the local journal of messages and facts."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.facts import (
    AthleteMessage,
    CheckInFact,
    Fact,
    MessageOutcome,
    ProcessingOutcome,
    SessionFact,
    SessionStatus,
    SleepQuality,
    UnavailabilityFact,
)
from mycoach.journal import FACTS_FILE, JOURNAL_DIR, LocalJournal

MESSAGE = AthleteMessage(
    message_id="message-1", received_at=datetime(2030, 1, 2, 8, tzinfo=UTC), text="hello"
)
"""An invented message."""


def test_messages_and_facts_are_read_back(tmp_path: Path) -> None:
    """Each kind of fact comes back with its own type, in order."""
    journal = LocalJournal(tmp_path)
    facts: list[Fact] = [
        SessionFact(
            message_id="message-1",
            status=SessionStatus.ANNOUNCED,
            day=None,
            sport=None,
            label=None,
            duration_minutes=None,
            intensity=None,
            effort=None,
            in_group=None,
        ),
        CheckInFact(
            message_id="message-1",
            day=date(2030, 1, 2),
            sleep_quality=SleepQuality.POOR,
            heavy_legs=None,
        ),
        UnavailabilityFact(message_id="message-1", day=date(2030, 1, 4)),
    ]

    journal.record_message(MESSAGE)
    journal.record_facts(facts)

    assert journal.messages() == [MESSAGE]
    assert journal.facts() == facts


def test_empty_journal_reads_as_empty(tmp_path: Path) -> None:
    """A journal never written has no message and no fact, and recording nothing adds none."""
    journal = LocalJournal(tmp_path)
    journal.record_facts([])

    assert journal.messages() == []
    assert journal.facts() == []
    assert not (tmp_path / JOURNAL_DIR).exists()


def test_corrupted_line_is_reported_without_its_content(tmp_path: Path) -> None:
    """An invalid line stops the read with its number, never its content."""
    path = tmp_path / JOURNAL_DIR / FACTS_FILE
    path.parent.mkdir(parents=True)
    path.write_text('{"kind": "session", "secret": "x"}\n', encoding="utf-8")

    with pytest.raises(ConfigurationError, match="line 1") as error:
        LocalJournal(tmp_path).facts()

    assert "secret" not in str(error.value)


def test_outcomes_are_read_back(tmp_path: Path) -> None:
    """Each message outcome comes back in order."""
    journal = LocalJournal(tmp_path)
    outcomes = [
        MessageOutcome(message_id="message-1", outcome=ProcessingOutcome.UNDERSTOOD),
        MessageOutcome(message_id="message-2", outcome=ProcessingOutcome.RETRY_LATER),
    ]

    for outcome in outcomes:
        journal.record_outcome(outcome)

    assert journal.outcomes() == outcomes
