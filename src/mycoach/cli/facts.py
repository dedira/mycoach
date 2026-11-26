"""Command `mycoach-facts`: show what the coach recorded, and remove what is wrong.

The athlete's messages stay as they were written: only the facts drawn from them are
removed, and they are moved to a file of their own, so a removal can be undone by hand.
"""

import argparse
import sys
from enum import StrEnum

from mycoach.application.facts import recorded_facts, remove_facts
from mycoach.cli.describe import describe
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.errors import MyCoachError
from mycoach.fact_references import EXAMPLE_REFERENCE, SHOWN_PREFIX_LENGTH


class Action(StrEnum):
    """What the command does."""

    LIST = "list"
    REMOVE = "remove"


def main(argv: list[str] | None = None) -> int:
    """List the recorded facts, or remove some of them.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    arguments = _parser().parse_args(argv)
    try:
        if Action(arguments.action) is Action.LIST:
            _list()
        else:
            _remove(arguments.references)
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT_OK


def _parser() -> argparse.ArgumentParser:
    """Describe the command line.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser(
        prog="mycoach-facts", description="Show or remove what the coach recorded."
    )
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser(Action.LIST, help="show every recorded fact with its reference")
    remove = actions.add_parser(
        Action.REMOVE,
        help=f"remove facts by reference: {EXAMPLE_REFERENCE} for one, the part before / for all",
    )
    remove.add_argument("references", nargs="+", help="references shown by the list action")
    return parser


def _list() -> None:
    """Print every recorded fact under the message it comes from.

    Raises:
        ConfigurationError: The journal cannot be read.
    """
    recorded = recorded_facts()
    if not recorded.facts:
        print("Nothing recorded.")
        return
    shown_message = None
    for item in recorded.facts:
        message_id = item.fact.message_id
        if message_id != shown_message:
            shown_message = message_id
            message = recorded.messages.get(message_id)
            prefix = message_id[:SHOWN_PREFIX_LENGTH]
            if message is None:
                print(f"{prefix}: message missing from the journal")
            else:
                print(f'{prefix}, {message.received_at:%A %Y-%m-%d %H:%M}: "{message.text}"')
        print(f"  {item.reference}  {describe(item.fact)}")


def _remove(references: list[str]) -> None:
    """Remove the facts named, all or none, and print them.

    Args:
        references: References the athlete gave.

    Raises:
        FactReferenceError: A reference names no single recorded fact or message.
        JournalChangedError: The journal changed since the facts were chosen.
    """
    removed = remove_facts(references)
    print("Removed:")
    for fact in removed.facts:
        print(f"  {describe(fact)}")
    print(f"Kept in {removed.kept_in}, to find them again.")


if __name__ == "__main__":
    sys.exit(main())
