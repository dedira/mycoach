"""Command `mycoach-say`: send one message to the coach, which records what it states.

The message is saved first, so that it is never lost, even when the model fails. Its
processing outcome is then recorded, so a failed message is never mistaken for one that
stated nothing.
"""

import argparse
import sys

from mycoach.application.messages import send_message
from mycoach.cli.describe import describe
from mycoach.cli.memory import proposal_line
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.errors import MyCoachError
from mycoach.facts import Fact, ProcessingOutcome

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
    try:
        result = send_message(text)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    if result.outcome is not ProcessingOutcome.UNDERSTOOD:
        print(f"{SAVED} {ADVICE[result.outcome].format(error=result.failure)}", file=sys.stderr)
        return EXIT_ERROR
    if result.facts or not result.memory_updates:
        _print_facts(result.facts)
    for outcome in result.proposals:
        print(proposal_line(outcome))
    if result.proposals_failure is not None:
        print(
            "Your message is recorded, but nothing could be proposed to remember: "
            f"{result.proposals_failure}",
            file=sys.stderr,
        )
    return EXIT_OK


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
