"""Command `mycoach-say`: send one message to the coach, which records what it states.

The message is saved first, so that it is never lost, even when the model fails. Its
processing outcome is then recorded, so a failed message is never mistaken for one that
stated nothing.
"""

import argparse
import sys
import uuid
from datetime import datetime

from mycoach.cli.describe import describe
from mycoach.cli.memory import propose_changes
from mycoach.cli.model import model_gateway
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory
from mycoach.errors import (
    LanguageModelAnswerError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
    MyCoachError,
)
from mycoach.facts import AthleteMessage, Fact, MessageOutcome, ProcessingOutcome
from mycoach.journal import LocalJournal
from mycoach.understanding import understand

SAVED = "error: your message is saved, but the coach"
"""Start of every failure message: the athlete's words are never lost."""

ADVICE = {
    ProcessingOutcome.RETRY_LATER: "could not process it now ({error}). Send it again later.",
    ProcessingOutcome.NOT_UNDERSTOOD: "could not understand it. Rephrase it and send it again.",
    ProcessingOutcome.NOT_PROCESSED: "could not process it ({error}).",
}
"""What the athlete is told for each failed outcome."""


def main(argv: list[str] | None = None) -> int:
    """Save a message, record the facts it states and print them.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    text = _parse_arguments(argv)
    now = datetime.now().astimezone()
    data_dir = data_directory()
    journal = LocalJournal(data_dir)
    message = AthleteMessage(message_id=str(uuid.uuid4()), received_at=now, text=text)
    journal.record_message(message)
    try:
        understanding = understand(message, now.date(), model_gateway())
    except MyCoachError as error:
        outcome = _failed_outcome(error)
        journal.record_outcome(MessageOutcome(message_id=message.message_id, outcome=outcome))
        print(f"{SAVED} {ADVICE[outcome].format(error=error)}", file=sys.stderr)
        return EXIT_ERROR
    journal.record_facts(understanding.facts)
    journal.record_outcome(
        MessageOutcome(message_id=message.message_id, outcome=ProcessingOutcome.UNDERSTOOD)
    )
    if understanding.facts or not understanding.memory_updates:
        _print_facts(understanding.facts)
    failure: str | None = None
    try:
        lines = propose_changes(understanding.memory_updates, message.message_id, now)
    except MyCoachError as error:
        lines = []
        failure = f"Your message is recorded, but nothing could be proposed to remember: {error}"
    for line in lines:
        print(line)
    if failure is not None:
        print(failure, file=sys.stderr)
    return EXIT_OK


def _failed_outcome(error: MyCoachError) -> ProcessingOutcome:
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


def _parse_arguments(argv: list[str] | None) -> str:
    """Read the message from the command line.

    Args:
        argv: Arguments to parse, `sys.argv[1:]` when `None`.

    Returns:
        The message, its words joined by spaces.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-say", description="Send one message to the coach."
    )
    parser.add_argument("words", nargs="+", help="the message, quoted or not")
    return " ".join(parser.parse_args(argv).words)


def _print_facts(facts: list[Fact]) -> None:
    """Print what was recorded, one line per fact.

    Args:
        facts: Recorded facts.
    """
    if not facts:
        print("Nothing to record from your message.")
        return
    print("Recorded from your message:")
    for fact in facts:
        print(f"  {describe(fact)}")


if __name__ == "__main__":
    sys.exit(main())
