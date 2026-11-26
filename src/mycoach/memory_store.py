"""Proposals to change the coach's memory, the athlete's decisions, and the changes made.

Proposals and decisions are appended to JSON Lines files under the data directory, so
what was proposed and what the athlete decided stay visible. Accepting a proposal
rewrites the constraints file all at once and records it before and after the change.
"""

import datetime as dt
import os
import stat
import tempfile
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from mycoach.constraints import AthleteConstraints
from mycoach.errors import ConfigurationError, ConstraintsChangedError, MemoryReferenceError
from mycoach.memory import MemoryUpdate
from mycoach.write_lock import WriteLock

MEMORY_DIR = "coach"
"""Folder of the memory files under the data directory, beside the journal."""

PROPOSALS_FILE = "memory_proposals.jsonl"
"""Proposed changes, one per line."""

DECISIONS_FILE = "memory_decisions.jsonl"
"""The athlete's decision on each proposal, one per line."""

CHANGES_FILE = "memory_changes.jsonl"
"""Each change written to the constraints file, before and after, one per line."""

REWRITE_SUFFIX = ".rewrite"
"""Suffix of the copy written before it replaces the constraints file."""

SHOWN_ID_LENGTH = 8
"""Characters of a proposal identifier shown to the athlete, enough to tell them apart."""


class Decision(StrEnum):
    """What the athlete decided about a proposal."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"


class MemoryProposal(BaseModel):
    """A change the coach proposes to remember.

    Attributes:
        proposal_id: Its identifier.
        message_id: The message it comes from.
        proposed_at: When, with the time zone.
        update: The change.
        description: What it would remember, as shown to the athlete.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    message_id: str
    proposed_at: AwareDatetime
    update: MemoryUpdate
    description: str

    @property
    def reference(self) -> str:
        """Give the short reference the athlete types.

        Returns:
            The start of the identifier.
        """
        return self.proposal_id[:SHOWN_ID_LENGTH]


class MemoryDecision(BaseModel):
    """The athlete's decision about a proposal.

    Attributes:
        proposal_id: The proposal.
        decision: Accepted or rejected.
        decided_at: When, with the time zone.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    decision: Decision
    decided_at: AwareDatetime


class MemoryChange(BaseModel):
    """A change written to the constraints file.

    Attributes:
        proposal_id: The accepted proposal.
        changed_at: When, with the time zone.
        before: The constraints before.
        after: The constraints after.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    changed_at: AwareDatetime
    before: AthleteConstraints
    after: AthleteConstraints


class LocalMemoryStore:
    """Appends and reads proposals, decisions and changes of the memory."""

    def __init__(self, data_dir: Path, lock: WriteLock) -> None:
        """Set the memory folder and the lock its writes take.

        Args:
            data_dir: Data directory, such as `data/`.
            lock: The write lock of the data directory.
        """
        self._dir = data_dir / MEMORY_DIR
        self._lock = lock

    def propose(self, proposal: MemoryProposal) -> None:
        """Record a proposal.

        Args:
            proposal: The proposal.

        Raises:
            ConfigurationError: The file cannot be written.
        """
        self._append(PROPOSALS_FILE, proposal.model_dump_json())

    def pending(self) -> list[MemoryProposal]:
        """List the proposals the athlete has not decided on.

        Returns:
            Those proposals, oldest first.

        Raises:
            ConfigurationError: A stored line is not valid.
        """
        decided = {
            d.proposal_id for d in self._read(DECISIONS_FILE, MemoryDecision.model_validate_json)
        }
        proposals = self._read(PROPOSALS_FILE, MemoryProposal.model_validate_json)
        return [p for p in proposals if p.proposal_id not in decided]

    def proposal(self, proposal_id: str) -> MemoryProposal:
        """Find a proposal by its whole identifier, decided or not.

        Args:
            proposal_id: Its identifier.

        Returns:
            The proposal.

        Raises:
            MemoryReferenceError: No proposal has this identifier.
            ConfigurationError: A stored line is not valid.
        """
        for proposal in self._read(PROPOSALS_FILE, MemoryProposal.model_validate_json):
            if proposal.proposal_id == proposal_id:
                return proposal
        raise MemoryReferenceError(f"no proposal has the identifier {proposal_id!r}")

    def decision_of(self, proposal: MemoryProposal) -> Decision | None:
        """Say what the athlete decided about a proposal.

        Args:
            proposal: The proposal.

        Returns:
            The decision, None while it is pending.

        Raises:
            ConfigurationError: A stored line is not valid.
        """
        decisions = self._read(DECISIONS_FILE, MemoryDecision.model_validate_json)
        for decision in decisions:
            if decision.proposal_id == proposal.proposal_id:
                return decision.decision
        return None

    def find(self, reference: str) -> MemoryProposal:
        """Find the pending proposal a reference names.

        Args:
            reference: The start of its identifier, as shown.

        Returns:
            The proposal.

        Raises:
            MemoryReferenceError: No pending proposal, or several, start with it.
            ConfigurationError: A stored line is not valid.
        """
        matches = [
            p
            for p in self.pending()
            if reference.strip() and p.proposal_id.startswith(reference.strip())
        ]
        if len(matches) != 1:
            raise MemoryReferenceError(
                f"{reference!r} names {'no' if not matches else 'several'} pending proposals"
            )
        return matches[0]

    def decide(self, proposal: MemoryProposal, decision: Decision, decided_at: dt.datetime) -> None:
        """Record the athlete's decision.

        Args:
            proposal: The proposal.
            decision: Accepted or rejected.
            decided_at: When, with the time zone.

        Raises:
            ConfigurationError: The file cannot be written.
        """
        record = MemoryDecision(
            proposal_id=proposal.proposal_id, decision=decision, decided_at=decided_at
        )
        self._append(DECISIONS_FILE, record.model_dump_json())

    def write_constraints(
        self,
        path: Path,
        proposal: MemoryProposal,
        before: AthleteConstraints,
        after: AthleteConstraints,
        changed_at: dt.datetime,
    ) -> None:
        """Record a change, then replace the constraints file with the new constraints.

        The new file is written to a private copy beside the real one, a link followed,
        then swapped in with the permissions of the old one. The change, with the file
        before it, is recorded once the new file is in place, so the log never holds a
        change that did not happen. Under the write lock, the file is read again first:
        if it no longer holds `before`, another writer changed it, which only a lock
        that did not exclude that writer allows, and nothing is written.

        Args:
            path: The athlete's constraints file.
            proposal: The accepted proposal.
            before: The constraints before.
            after: The constraints after.
            changed_at: When, with the time zone.

        Raises:
            ConfigurationError: A file cannot be read or written.
            ConstraintsChangedError: The file no longer holds `before`.
            WriteLockTimeoutError: Another writer held the write lock too long.
        """
        with self._lock.held():
            if AthleteConstraints.load(path) != before:
                raise ConstraintsChangedError(
                    "The constraints changed while they were being written: try again"
                )
            self._replace_constraints(path, after)
            self._append(
                CHANGES_FILE,
                MemoryChange(
                    proposal_id=proposal.proposal_id,
                    changed_at=changed_at,
                    before=before,
                    after=after,
                ).model_dump_json(),
            )

    def _replace_constraints(self, path: Path, after: AthleteConstraints) -> None:
        """Replace the constraints file all at once, keeping its permissions.

        Args:
            path: The athlete's constraints file.
            after: The new constraints.

        Raises:
            ConfigurationError: The file cannot be written.
        """
        target = path.resolve()
        try:
            mode = stat.S_IMODE(target.stat().st_mode)
            descriptor, name = tempfile.mkstemp(
                dir=target.parent, prefix=target.name, suffix=REWRITE_SUFFIX
            )
        except OSError as error:
            raise ConfigurationError(
                f"Cannot write the constraints file {path}: {error}"
            ) from error
        copy = Path(name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as rewritten:
                os.fchmod(rewritten.fileno(), mode)
                rewritten.write(after.model_dump_json(indent=2) + "\n")
                rewritten.flush()
                os.fsync(rewritten.fileno())
            copy.replace(target)
            folder = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
        except OSError as error:
            copy.unlink(missing_ok=True)
            raise ConfigurationError(
                f"Cannot write the constraints file {path}: {error}"
            ) from error

    def _append(self, name: str, line: str) -> None:
        """Append one line to a memory file.

        Args:
            name: File name.
            line: A JSON document.

        Raises:
            ConfigurationError: The file cannot be written.
        """
        try:
            with self._lock.held():
                self._dir.mkdir(parents=True, exist_ok=True)
                with (self._dir / name).open("a", encoding="utf-8") as records:
                    records.write(line + "\n")
                    records.flush()
                    os.fsync(records.fileno())
        except OSError as error:
            raise ConfigurationError(f"Cannot write {self._dir / name}: {error}") from error

    def _read[T](self, name: str, parse: Callable[[str], T]) -> list[T]:
        """Read and validate every line of one memory file.

        Args:
            name: File name.
            parse: Validates one line.

        Returns:
            The records, none when the file does not exist yet.

        Raises:
            ConfigurationError: A line is not valid, or the file cannot be read.
        """
        path = self._dir / name
        if not path.is_file():
            return []
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise ConfigurationError(f"Cannot read {path}: {error}") from error
        records: list[T] = []
        for number, line in enumerate(lines, 1):
            try:
                records.append(parse(line))
            except ValidationError:
                raise ConfigurationError(f"Invalid memory line {number} in {path}") from None
        return records
