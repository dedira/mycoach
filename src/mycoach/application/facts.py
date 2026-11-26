"""Fact operations: list what the coach recorded, and remove what is wrong.

The athlete's messages stay as they were written: only the facts drawn from them are
removed, and they are moved to a file of their own, so a removal can be undone by hand.
"""

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from mycoach.application.settings import data_directory, write_lock
from mycoach.fact_references import ReferencedFact, reference_facts, select_facts
from mycoach.facts import AthleteMessage, Fact
from mycoach.journal import JOURNAL_DIR, REMOVED_FACTS_FILE, LocalJournal


class RecordedFacts(BaseModel):
    """Every recorded fact with its reference, and the messages they come from.

    Attributes:
        facts: The facts, with their references.
        messages: The athlete's messages, by identifier.
    """

    model_config = ConfigDict(frozen=True)

    facts: list[ReferencedFact]
    messages: dict[str, AthleteMessage]


class RemovedFacts(BaseModel):
    """Facts removed, and where they are kept.

    Attributes:
        facts: The facts removed.
        kept_in: The file they were moved to.
    """

    model_config = ConfigDict(frozen=True)

    facts: list[Fact]
    kept_in: Path


def recorded_facts() -> RecordedFacts:
    """Read every recorded fact and the messages they come from.

    Returns:
        The facts and messages.

    Raises:
        ConfigurationError: The journal cannot be read.
    """
    journal = LocalJournal(data_directory(), write_lock())
    facts = reference_facts(journal.facts())
    if not facts:
        return RecordedFacts(facts=[], messages={})
    return RecordedFacts(
        facts=facts,
        messages={message.message_id: message for message in journal.messages()},
    )


def remove_facts(references: list[str]) -> RemovedFacts:
    """Remove the facts named, all or none.

    Args:
        references: References the athlete gave.

    Returns:
        The facts removed and where they are kept.

    Raises:
        FactReferenceError: A reference names no single recorded fact or message.
        JournalChangedError: The journal changed since the facts were chosen.
    """
    data_dir = data_directory()
    journal = LocalJournal(data_dir, write_lock())
    selected = select_facts(journal.facts(), references)
    removed = journal.remove_facts(
        {item.index: item.fact for item in selected}, datetime.now().astimezone()
    )
    return RemovedFacts(facts=removed, kept_in=data_dir / JOURNAL_DIR / REMOVED_FACTS_FILE)
