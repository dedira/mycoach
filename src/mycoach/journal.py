"""Local journal of the athlete's messages and of the facts recorded from them.

One JSON Lines file each, under the data directory. Its content is personal and never
committed. Facts the athlete removes are moved to a file of their own, never lost.
"""

from collections.abc import Callable, Collection, Iterable
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from mycoach.errors import ConfigurationError
from mycoach.facts import AthleteMessage, Fact, MessageOutcome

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

REWRITE_SUFFIX = ".rewrite"
"""Suffix of the copy a journal file is written to before it replaces the file, so an
interrupted rewrite never leaves a half-written journal."""

FACT_ADAPTER: TypeAdapter[Fact] = TypeAdapter(Fact)
"""Reads and writes any kind of fact."""


class RemovedFact(BaseModel):
    """A fact the athlete removed, kept apart so it can be found again.

    Attributes:
        removed_at: When the athlete removed it, with the time zone.
        fact: The fact, as it was recorded.
    """

    model_config = ConfigDict(frozen=True)

    removed_at: datetime
    fact: Fact


class LocalJournal:
    """Appends messages, facts and processing outcomes to JSON Lines files, and reads them back."""

    def __init__(self, data_dir: Path) -> None:
        """Set the journal folder.

        Args:
            data_dir: Data directory, such as `data/`.
        """
        self._dir = data_dir / JOURNAL_DIR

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

    def remove_facts(self, indexes: Collection[int], removed_at: datetime) -> list[Fact]:
        """Move facts out of the journal, into the file of removed facts.

        They are copied to the removed facts first, then the journal is rewritten without
        them, so a failure between the two keeps them twice, never zero times.

        Args:
            indexes: Places of the facts in the journal, 0 for the first recorded.
            removed_at: When the athlete removed them.

        Returns:
            The removed facts, in journal order.

        Raises:
            ConfigurationError: A line of the journal is not a valid fact.
        """
        facts = self.facts()
        removed = [fact for index, fact in enumerate(facts) if index in indexes]
        kept = [fact for index, fact in enumerate(facts) if index not in indexes]
        self._append(
            REMOVED_FACTS_FILE,
            [RemovedFact(removed_at=removed_at, fact=fact).model_dump_json() for fact in removed],
        )
        if removed:
            self._rewrite(FACTS_FILE, [FACT_ADAPTER.dump_json(fact).decode() for fact in kept])
        return removed

    def _rewrite(self, name: str, lines: list[str]) -> None:
        """Replace one journal file with new lines, all at once.

        Args:
            name: File name.
            lines: JSON documents, one per line.
        """
        path = self._dir / name
        copy = path.with_name(name + REWRITE_SUFFIX)
        copy.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        copy.replace(path)

    def _append(self, name: str, lines: list[str]) -> None:
        """Append lines to one journal file.

        Args:
            name: File name.
            lines: JSON documents, one per line.
        """
        if not lines:
            return
        self._dir.mkdir(parents=True, exist_ok=True)
        with (self._dir / name).open("a", encoding="utf-8") as journal:
            journal.writelines(line + "\n" for line in lines)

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
