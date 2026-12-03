"""Local journal of the athlete's messages and of the facts recorded from them.

One JSON Lines file each, under the data directory. Its content is personal and never
committed. Facts the athlete removes are moved to a file of their own, never lost.
"""

import uuid
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from mycoach.disk import to_disk, write_whole
from mycoach.errors import ConfigurationError, JournalChangedError
from mycoach.facts import AthleteMessage, Fact, MessageOutcome
from mycoach.write_lock import WriteLock

JOURNAL_DIR = "coach"
"""Folder of the journal under the data directory."""

MESSAGES_FILE = "messages.jsonl"
"""File of the athlete's messages, one per line."""

FACTS_FILE = "facts.jsonl"
"""File of the recorded facts, one per line."""

OUTCOMES_FILE = "outcomes.jsonl"
"""File of the processing outcome of each message, one per line."""

REMOVED_FACTS_FILE = "removed_facts.jsonl"
"""File of the facts the athlete removed, with when, one per line."""

FACT_ADAPTER: TypeAdapter[Fact] = TypeAdapter(Fact)
"""Reads and writes any kind of fact."""


class RemovedFact(BaseModel):
    """A fact the athlete removed, kept apart so it can be found again.

    Attributes:
        removed_at: When the athlete removed it, with the time zone.
        fact: The fact, as it was recorded.
        removal_id: The removal it left with, when the operation removing it names one
            so it can be undone; None otherwise.
    """

    model_config = ConfigDict(frozen=True)

    removed_at: datetime
    fact: Fact
    removal_id: uuid.UUID | None = None


class LocalJournal:
    """Appends messages, facts and processing outcomes to JSON Lines files, and reads them back."""

    def __init__(self, data_dir: Path, lock: WriteLock) -> None:
        """Set the journal folder and the lock its writes take.

        Args:
            data_dir: Data directory, such as `data/`.
            lock: The write lock of the data directory.
        """
        self._dir = data_dir / JOURNAL_DIR
        self._lock = lock

    def record_message(self, message: AthleteMessage) -> None:
        """Append one message.

        Args:
            message: The athlete's message.
        """
        self._append(MESSAGES_FILE, [message.model_dump_json()])

    def record_facts(self, facts: Iterable[Fact]) -> None:
        """Append facts, in order.

        Args:
            facts: Facts to append.
        """
        self._append(FACTS_FILE, [FACT_ADAPTER.dump_json(fact).decode() for fact in facts])

    def record_outcome(self, outcome: MessageOutcome) -> None:
        """Append the processing outcome of a message.

        Args:
            outcome: The outcome.
        """
        self._append(OUTCOMES_FILE, [outcome.model_dump_json()])

    def outcomes(self) -> list[MessageOutcome]:
        """Read every processing outcome.

        Returns:
            The outcomes, oldest first.

        Raises:
            ConfigurationError: A line is not a valid outcome.
        """
        return self._read(OUTCOMES_FILE, MessageOutcome.model_validate_json)

    def messages(self) -> list[AthleteMessage]:
        """Read every recorded message.

        Returns:
            The messages, oldest first.

        Raises:
            ConfigurationError: A line is not a valid message.
        """
        return self._read(MESSAGES_FILE, AthleteMessage.model_validate_json)

    def facts(self) -> list[Fact]:
        """Read every recorded fact.

        Returns:
            The facts, oldest first.

        Raises:
            ConfigurationError: A line is not a valid fact.
        """
        return self._read(FACTS_FILE, FACT_ADAPTER.validate_json)

    def removed_facts(self) -> list[RemovedFact]:
        """Read every fact the athlete removed.

        Returns:
            The removed facts, oldest removal first.

        Raises:
            ConfigurationError: A line is not a valid removed fact.
        """
        return self._read(REMOVED_FACTS_FILE, RemovedFact.model_validate_json)

    def remove_facts(
        self,
        expected: Mapping[int, Fact],
        removed_at: datetime,
        removal_id: uuid.UUID | None = None,
    ) -> list[Fact]:
        """Move facts out of the journal, into the file of removed facts.

        They are copied to the removed facts and written to disk first, then the journal
        is rewritten without them, so a failure between the two keeps them twice, never
        zero times. The write lock is held throughout, so no other writer records a fact
        meanwhile. Nothing is removed if the journal no longer holds the expected facts
        at their places, because it changed since they were chosen. The journal is not
        rewritten if it changed while the lock was held, which only a lock that did not
        exclude the other writer allows: the facts then stay in the journal and are also
        listed as removed, so removing them again lists them twice there.

        Args:
            expected: The facts to remove, by place in the journal, 0 for the first.
            removed_at: When the athlete removed them.
            removal_id: Names this removal, so it can be undone; None when nothing will.

        Returns:
            The removed facts, in journal order.

        Raises:
            ConfigurationError: A line of the journal is not a valid fact.
            JournalChangedError: The journal changed since the facts were chosen.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            facts = self.facts()
            indexes = set(expected)
            still_there = all(
                0 <= index < len(facts) and facts[index] == fact for index, fact in expected.items()
            )
            if not still_there:
                raise JournalChangedError("the recorded facts changed: list them again")
            removed = [fact for index, fact in enumerate(facts) if index in indexes]
            kept = [fact for index, fact in enumerate(facts) if index not in indexes]
            self._append(
                REMOVED_FACTS_FILE,
                [
                    RemovedFact(
                        removed_at=removed_at, fact=fact, removal_id=removal_id
                    ).model_dump_json()
                    for fact in removed
                ],
            )
            if not removed:
                return removed
            if self.facts() != facts:
                raise JournalChangedError("the recorded facts changed while removing: try again")
            self._rewrite(FACTS_FILE, [FACT_ADAPTER.dump_json(fact).decode() for fact in kept])
            return removed

    def _rewrite(self, name: str, lines: list[str]) -> None:
        """Replace one journal file with new lines, all at once.

        Args:
            name: File name.
            lines: JSON documents, one per line.
        """
        write_whole(self._dir / name, "".join(line + "\n" for line in lines))

    def _append(self, name: str, lines: list[str]) -> None:
        """Append lines to one journal file.

        Args:
            name: File name.
            lines: JSON documents, one per line.
        """
        if not lines:
            return
        with self._lock.held():
            self._dir.mkdir(parents=True, exist_ok=True)
            with (self._dir / name).open("a", encoding="utf-8") as journal:
                journal.writelines(line + "\n" for line in lines)
                to_disk(journal)

    def _read[T](self, name: str, parse: Callable[[str], T]) -> list[T]:
        """Read and validate every line of one journal file.

        Args:
            name: File name.
            parse: Validates one line into a record.

        Returns:
            The records, none when the file does not exist yet.

        Raises:
            ConfigurationError: A line is not a valid record. Its content is not quoted.
        """
        path = self._dir / name
        if not path.is_file():
            return []
        records: list[T] = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                records.append(parse(line))
            except ValidationError:
                raise ConfigurationError(f"Invalid journal line {number} in {path}") from None
        return records
