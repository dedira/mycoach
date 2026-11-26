"""Message operation: send one message to the coach, which records what it states.

The message is saved first, so that it is never lost, even when the model fails. Its
processing outcome is then recorded, so a failed message is never mistaken for one that
stated nothing.
"""

import logging
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mycoach.application.memory import ProposalOutcome, propose_changes
from mycoach.application.model import model_gateway
from mycoach.application.settings import data_directory, write_lock
from mycoach.errors import (
    LanguageModelAnswerError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
    MyCoachError,
)
from mycoach.facts import AthleteMessage, Fact, MessageOutcome, ProcessingOutcome
from mycoach.journal import LocalJournal
from mycoach.memory import MemoryUpdate
from mycoach.understanding import understand

LOGGER = logging.getLogger(__name__)
"""Logs why a message could not be processed or its changes proposed."""


class MessageResult(BaseModel):
    """What came of one message.

    Attributes:
        message: The message, as saved.
        outcome: How its processing ended.
        failure: Why it could not be processed, None when it was understood.
        facts: The facts recorded from it.
        memory_updates: The changes to the memory it states.
        proposals: What happened to each change.
        proposals_failure: Why no change could be proposed, None when they could.
    """

    model_config = ConfigDict(frozen=True)

    message: AthleteMessage
    outcome: ProcessingOutcome
    failure: str | None
    facts: list[Fact]
    memory_updates: list[MemoryUpdate]
    proposals: list[ProposalOutcome]
    proposals_failure: str | None


def send_message(text: str) -> MessageResult:
    """Save a message, record the facts it states and propose the changes to the memory.

    Args:
        text: The athlete's words.

    Returns:
        What came of it. A failure of the model is recorded as the message's outcome.

    Raises:
        ConfigurationError: The journal cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    return process_message(receive_message(str(uuid.uuid4()), text))


def receive_message(message_id: str, text: str) -> AthleteMessage:
    """Save a message as it arrives, before anything else, so it is never lost.

    A message already saved under this identifier is not saved again, so a retry after
    a failed answer keeps one copy.

    Args:
        message_id: Its identifier.
        text: The athlete's words.

    Returns:
        The message, as saved.

    Raises:
        ConfigurationError: The journal cannot be read or written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    lock = write_lock()
    journal = LocalJournal(data_directory(), lock)
    with lock.held():
        saved = saved_message(message_id)
        if saved is not None:
            return saved
        message = AthleteMessage(
            message_id=message_id, received_at=datetime.now().astimezone(), text=text
        )
        journal.record_message(message)
    return message


def saved_message(message_id: str) -> AthleteMessage | None:
    """Find a saved message by its identifier.

    Args:
        message_id: Its identifier.

    Returns:
        The message, None when none was saved under it.

    Raises:
        ConfigurationError: The journal cannot be read.
    """
    messages = LocalJournal(data_directory(), write_lock()).messages()
    return next((m for m in messages if m.message_id == message_id), None)


def is_processed(message_id: str) -> bool:
    """Say whether a saved message has its processing outcome recorded.

    Args:
        message_id: Its identifier.

    Returns:
        True when it was processed, whatever the outcome.

    Raises:
        ConfigurationError: The journal cannot be read.
    """
    outcomes = LocalJournal(data_directory(), write_lock()).outcomes()
    return any(outcome.message_id == message_id for outcome in outcomes)


def process_message(message: AthleteMessage) -> MessageResult:
    """Record the facts a saved message states and propose the changes to the memory.

    The message is read as of the day it was received, even when it waited in a queue.

    Args:
        message: The message, already saved.

    Returns:
        What came of it. A failure of the model is recorded as the message's outcome.

    Raises:
        ConfigurationError: The journal cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    now = message.received_at
    journal = LocalJournal(data_directory(), write_lock())
    try:
        understanding = understand(message, now.date(), model_gateway())
    except MyCoachError as error:
        LOGGER.warning("Message %s not processed: %s", message.message_id, error)
        outcome = failed_outcome(error)
        journal.record_outcome(MessageOutcome(message_id=message.message_id, outcome=outcome))
        return MessageResult(
            message=message,
            outcome=outcome,
            failure=str(error),
            facts=[],
            memory_updates=[],
            proposals=[],
            proposals_failure=None,
        )
    journal.record_facts(understanding.facts)
    journal.record_outcome(
        MessageOutcome(message_id=message.message_id, outcome=ProcessingOutcome.UNDERSTOOD)
    )
    proposals: list[ProposalOutcome] = []
    proposals_failure: str | None = None
    try:
        proposals = propose_changes(understanding.memory_updates, message.message_id, now)
    except MyCoachError as error:
        LOGGER.warning("No change proposed from message %s: %s", message.message_id, error)
        proposals_failure = str(error)
    return MessageResult(
        message=message,
        outcome=ProcessingOutcome.UNDERSTOOD,
        failure=None,
        facts=understanding.facts,
        memory_updates=understanding.memory_updates,
        proposals=proposals,
        proposals_failure=proposals_failure,
    )


def failed_outcome(error: MyCoachError) -> ProcessingOutcome:
    """Classify a failure by what the athlete can do about it.

    Args:
        error: Why the message could not be processed.

    Returns:
        Retry later for a temporary provider failure, not understood for an answer the
        model got wrong (sending the same words again would fail the same way), not
        processed for anything else: settings, budget, privacy.
    """
    match error:
        case LanguageModelRateLimitError() | LanguageModelUnavailableError():
            return ProcessingOutcome.RETRY_LATER
        case LanguageModelAnswerError():
            return ProcessingOutcome.NOT_UNDERSTOOD
        case _:
            return ProcessingOutcome.NOT_PROCESSED
