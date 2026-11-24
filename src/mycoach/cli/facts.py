"""Command `mycoach-facts`: show what the coach recorded, and remove what is wrong.

The athlete's messages stay as they were written: only the facts drawn from them are
removed, and they are moved to a file of their own, so a removal can be undone by hand.
"""

import argparse
import sys
from datetime import datetime
from enum import StrEnum

from mycoach.cli.describe import describe
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK, data_directory
from mycoach.errors import MyCoachError
from mycoach.fact_references import SHOWN_PREFIX_LENGTH, reference_facts, select_facts
from mycoach.journal import REMOVED_FACTS_FILE, LocalJournal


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
    journal = LocalJournal(data_directory())
    try:
        if Action(arguments.action) is Action.LIST:
            _list(journal)
        else:
            _remove(journal, arguments.references)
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
        Action.REMOVE, help="remove facts by reference: 812bd20b/2 for one, 812bd20b for all"
    )
    remove.add_argument("references", nargs="+", help="references shown by the list action")
    return parser


def _list(journal: LocalJournal) -> None:
    """Print every recorded fact under the message it comes from.

    Args:
        journal: The athlete's journal.
    """
    referenced = reference_facts(journal.facts())
    if not referenced:
        print("Nothing recorded.")
        return
    texts = {message.message_id: message for message in journal.messages()}
    shown_message = None
    for item in referenced:
        message_id = item.fact.message_id
        if message_id != shown_message:
            shown_message = message_id
            message = texts.get(message_id)
            prefix = message_id[:SHOWN_PREFIX_LENGTH]
            if message is None:
                print(f"{prefix}: message missing from the journal")
            else:
                print(f'{prefix}, {message.received_at:%A %Y-%m-%d %H:%M}: "{message.text}"')
        print(f"  {item.reference}  {describe(item.fact)}")


def _remove(journal: LocalJournal, references: list[str]) -> None:
    """Remove the facts named, all or none, and print them.

    Args:
        journal: The athlete's journal.
        references: References the athlete gave.

    Raises:
        FactReferenceError: A reference names no single recorded fact or message.
    """
    selected = select_facts(journal.facts(), references)
    removed = journal.remove_facts({item.index for item in selected}, datetime.now().astimezone())
    print("Removed:")
    for fact in removed:
        print(f"  {describe(fact)}")
    print(f"Kept in {REMOVED_FACTS_FILE} under the data directory, to find them again.")


if __name__ == "__main__":
    sys.exit(main())
