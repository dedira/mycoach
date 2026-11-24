"""Unit tests for the local journal of messages and facts."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError, JournalChangedError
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
from mycoach.journal import FACTS_FILE, JOURNAL_DIR, REMOVED_FACTS_FILE, LocalJournal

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


REMOVED_AT = datetime(2030, 1, 3, 9, tzinfo=UTC)
"""When the athlete removes facts in the tests."""


def _unavailable_days(count: int) -> list[Fact]:
    """Build unavailable days of one message, one per day from 1 January 2030.

    Args:
        count: How many.

    Returns:
        The facts.
    """
    return [
        UnavailabilityFact(message_id="message-1", day=date(2030, 1, day))
        for day in range(1, count + 1)
    ]


def test_removed_facts_leave_the_journal_and_are_kept_apart(tmp_path: Path) -> None:
    """The other facts stay in order, the removed one is kept with when it was removed."""
    journal = LocalJournal(tmp_path)
    first, second, third = _unavailable_days(3)
    journal.record_facts([first, second, third])

    removed = journal.remove_facts({1: second}, REMOVED_AT)

    assert removed == [second]
    assert journal.facts() == [first, third]
    (kept,) = journal.removed_facts()
    assert (kept.fact, kept.removed_at) == (second, REMOVED_AT)


def test_removing_nothing_leaves_the_journal_untouched(tmp_path: Path) -> None:
    """No index means no file is written."""
    journal = LocalJournal(tmp_path)
    journal.record_facts(_unavailable_days(1))
    before = (tmp_path / JOURNAL_DIR / FACTS_FILE).stat().st_mtime_ns

    assert journal.remove_facts({}, REMOVED_AT) == []
    assert (tmp_path / JOURNAL_DIR / FACTS_FILE).stat().st_mtime_ns == before
    assert not (tmp_path / JOURNAL_DIR / REMOVED_FACTS_FILE).exists()


def test_journal_changed_since_choosing_removes_nothing(tmp_path: Path) -> None:
    """A fact no longer at its place means the journal changed: nothing moves."""
    journal = LocalJournal(tmp_path)
    first, second = _unavailable_days(2)
    journal.record_facts([first, second])

    with pytest.raises(JournalChangedError):
        journal.remove_facts({0: second}, REMOVED_AT)
    with pytest.raises(JournalChangedError):
        journal.remove_facts({2: second}, REMOVED_AT)
    assert journal.facts() == [first, second]
    assert journal.removed_facts() == []
