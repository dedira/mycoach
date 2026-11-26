"""Memory operations: show what the coach remembers, propose changes, accept or reject them.

The memory is the athlete's constraints file. Nothing is written before the athlete
accepts, and every change is kept with the file before and after it.
"""

import datetime as dt
import uuid
from collections.abc import Sequence
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from mycoach.application.settings import constraints_path, data_directory, write_lock
from mycoach.constraints import AthleteConstraints, DatedCommitment
from mycoach.days import DAYS_IN_WEEK
from mycoach.errors import MemoryConflictError, ProposalDecidedError
from mycoach.memory import DatedCommitmentUpdate, MemoryUpdate, apply_update, describe_update
from mycoach.memory_store import Decision, LocalMemoryStore
from mycoach.memory_store import MemoryProposal as MemoryProposal
from mycoach.week_plan import PlannedCommitment, commitments_on, week_days, week_start_of

PAST_DATE = "this date has passed"
"""Why a change about a past date is not proposed."""


class ProposalOutcome(BaseModel):
    """What happened to one change a message states.

    Attributes:
        description: The change, in words.
        proposal: The proposal waiting for the athlete, None when not proposed.
        not_proposed_because: Why it was not proposed, None when it was.
    """

    model_config = ConfigDict(frozen=True)

    description: str
    proposal: MemoryProposal | None
    not_proposed_because: str | None

    @model_validator(mode="after")
    def _proposed_or_explained(self) -> Self:
        """Check that a change is either proposed or said why not, never both or neither.

        Returns:
            The outcome.

        Raises:
            ValueError: Both or neither are given.
        """
        is_proposed = self.proposal is not None
        is_explained = self.not_proposed_because is not None
        if is_proposed == is_explained:
            raise ValueError("a change is either proposed or said why not")
        return self


class MemoryView(BaseModel):
    """What the coach remembers, what waits, and next week's fixed commitments.

    Attributes:
        constraints: The memory.
        upcoming_dated_commitments: Its dated commitments from today on.
        pending: Proposals waiting for a decision.
        next_week_start: Monday of next week.
        next_week_commitments: The fixed commitments of next week.
    """

    model_config = ConfigDict(frozen=True)

    constraints: AthleteConstraints
    upcoming_dated_commitments: list[DatedCommitment]
    pending: list[MemoryProposal]
    next_week_start: dt.date
    next_week_commitments: list[PlannedCommitment]


def show_memory(today: dt.date) -> MemoryView:
    """Read the memory and the proposals waiting for a decision.

    Args:
        today: The athlete's current date.

    Returns:
        The view.

    Raises:
        ConfigurationError: The constraints or the memory files cannot be read.
    """
    constraints = AthleteConstraints.load(constraints_path())
    next_monday = week_start_of(today) + dt.timedelta(days=DAYS_IN_WEEK)
    return MemoryView(
        constraints=constraints,
        upcoming_dated_commitments=[c for c in constraints.dated_commitments if c.date >= today],
        pending=LocalMemoryStore(data_directory(), write_lock()).pending(),
        next_week_start=next_monday,
        next_week_commitments=commitments_on(constraints, week_days(next_monday)),
    )


def accept_proposal(reference: str, now: dt.datetime) -> MemoryProposal:
    """Apply an accepted proposal to the current constraints and write them.

    Args:
        reference: The proposal's reference.
        now: The current time, with the time zone.

    Returns:
        The proposal accepted.

    Raises:
        MemoryReferenceError: The reference names no single pending proposal.
        MemoryConflictError: The proposal no longer fits the current constraints.
        ConstraintsChangedError: Another writer changed the constraints meanwhile.
        ConfigurationError: A file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    lock = write_lock()
    store = LocalMemoryStore(data_directory(), lock)
    with lock.held():
        proposal = store.find(reference)
        _accept(store, proposal, now)
    return proposal


def reject_proposal(reference: str, now: dt.datetime) -> MemoryProposal:
    """Record that the athlete rejected a proposal.

    Args:
        reference: The proposal's reference.
        now: The current time, with the time zone.

    Returns:
        The proposal rejected.

    Raises:
        MemoryReferenceError: The reference names no single pending proposal.
        ConfigurationError: A file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    lock = write_lock()
    store = LocalMemoryStore(data_directory(), lock)
    with lock.held():
        proposal = store.find(reference)
        store.decide(proposal, Decision.REJECTED, now)
    return proposal


def accept_proposal_by_id(proposal_id: str, now: dt.datetime) -> MemoryProposal:
    """Accept the proposal with this whole identifier; accepting it again changes nothing.

    Args:
        proposal_id: The proposal's identifier.
        now: The current time, with the time zone.

    Returns:
        The proposal accepted.

    Raises:
        MemoryReferenceError: No proposal has this identifier.
        ProposalDecidedError: The proposal was already rejected.
        MemoryConflictError: The proposal no longer fits the current constraints.
        ConstraintsChangedError: Another writer changed the constraints meanwhile.
        ConfigurationError: A file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _decide_by_id(proposal_id, Decision.ACCEPTED, now)


def reject_proposal_by_id(proposal_id: str, now: dt.datetime) -> MemoryProposal:
    """Reject the proposal with this whole identifier; rejecting it again changes nothing.

    Args:
        proposal_id: The proposal's identifier.
        now: The current time, with the time zone.

    Returns:
        The proposal rejected.

    Raises:
        MemoryReferenceError: No proposal has this identifier.
        ProposalDecidedError: The proposal was already accepted.
        ConfigurationError: A file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return _decide_by_id(proposal_id, Decision.REJECTED, now)


def _decide_by_id(proposal_id: str, decision: Decision, now: dt.datetime) -> MemoryProposal:
    """Decide a proposal named by its whole identifier, once.

    A second request deciding the same way, such as a double tap or a retry after a lost
    answer, finds it already decided and returns it without writing anything.

    Args:
        proposal_id: The proposal's identifier.
        decision: Accept or reject.
        now: The current time, with the time zone.

    Returns:
        The proposal.

    Raises:
        MemoryReferenceError: No proposal has this identifier.
        ProposalDecidedError: The proposal was already decided the other way.
        MemoryConflictError: An accepted proposal no longer fits the current constraints.
        ConstraintsChangedError: Another writer changed the constraints meanwhile.
        ConfigurationError: A file cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    lock = write_lock()
    store = LocalMemoryStore(data_directory(), lock)
    with lock.held():
        proposal = store.proposal(proposal_id)
        decided = store.decision_of(proposal)
        if decided is decision:
            return proposal
        if decided is not None:
            raise ProposalDecidedError(f"this proposal was already {decided}")
        if decision is Decision.ACCEPTED:
            _accept(store, proposal, now)
        else:
            store.decide(proposal, Decision.REJECTED, now)
    return proposal


def _accept(store: LocalMemoryStore, proposal: MemoryProposal, now: dt.datetime) -> None:
    """Apply a pending proposal to the current constraints, write them, record the decision.

    The caller holds the write lock.

    Args:
        store: The memory store.
        proposal: The pending proposal.
        now: The current time, with the time zone.

    Raises:
        MemoryConflictError: The proposal no longer fits the current constraints.
        ConstraintsChangedError: Another writer changed the constraints meanwhile.
        ConfigurationError: A file cannot be read or written.
    """
    path = constraints_path()
    before = AthleteConstraints.load(path)
    after = apply_update(before, proposal.update)
    store.write_constraints(path, proposal, before, after, now)
    store.decide(proposal, Decision.ACCEPTED, now)


def propose_changes(
    updates: Sequence[MemoryUpdate], message_id: str, now: dt.datetime
) -> list[ProposalOutcome]:
    """Turn the changes a message states into proposals, and say what happened to each.

    Args:
        updates: The changes.
        message_id: The message they come from.
        now: The current time, with the time zone.

    Returns:
        One outcome per change: proposed, or not proposed with why.

    Raises:
        ConfigurationError: The constraints or the memory files cannot be read or written.
    """
    if not updates:
        return []
    constraints = AthleteConstraints.load(constraints_path())
    store = LocalMemoryStore(data_directory(), write_lock())
    outcomes: list[ProposalOutcome] = []
    for update in updates:
        description = describe_update(update, constraints)
        is_past = isinstance(update, DatedCommitmentUpdate) and update.date < now.date()
        if is_past:
            outcomes.append(_not_proposed(description, PAST_DATE))
            continue
        try:
            apply_update(constraints, update)
        except MemoryConflictError as error:
            outcomes.append(_not_proposed(description, str(error)))
            continue
        proposal = MemoryProposal(
            proposal_id=str(uuid.uuid4()),
            message_id=message_id,
            proposed_at=now,
            update=update,
            description=description,
        )
        store.propose(proposal)
        outcomes.append(
            ProposalOutcome(description=description, proposal=proposal, not_proposed_because=None)
        )
    return outcomes


def _not_proposed(description: str, reason: str) -> ProposalOutcome:
    """Record a change that is not proposed.

    Args:
        description: The change, in words.
        reason: Why.

    Returns:
        The outcome.
    """
    return ProposalOutcome(description=description, proposal=None, not_proposed_because=reason)
