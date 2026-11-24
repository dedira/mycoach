"""Short references the athlete uses to point at recorded facts, such as `812bd20b/2`.

A reference starts with the beginning of a message identifier. Alone, it names every
fact recorded from that message; followed by a slash and a position (1 for the first),
it names one of them. Positions count the facts of the message as the journal holds them
now, so a removal shifts the ones after it: references always come from the latest list.
"""

import re
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict

from mycoach.errors import FactReferenceError
from mycoach.facts import Fact

SHOWN_PREFIX_LENGTH = 8
"""Characters of the message identifier shown in a reference, enough to tell messages
apart in a personal journal. A longer start is accepted too."""

POSITION_SEPARATOR = "/"
"""Separates the message from the fact's position in a reference."""

EXAMPLE_REFERENCE = "812bd20b/2"
"""Reference shown to the athlete as an example."""

POSITION_DIGITS = re.compile(r"[0-9]+")
"""A position, written in ASCII digits only."""


class ReferencedFact(BaseModel):
    """A recorded fact and how the athlete can point at it.

    Attributes:
        reference: Its reference, such as `812bd20b/2`.
        position: Its position in the message, 1 for the first.
        index: Its place in the journal, 0 for the first fact recorded.
        fact: The fact.
    """

    model_config = ConfigDict(frozen=True)

    reference: str
    position: int
    index: int
    fact: Fact


def reference_facts(facts: Sequence[Fact]) -> list[ReferencedFact]:
    """Give every fact its reference.

    Args:
        facts: Facts as the journal holds them, oldest first.

    Returns:
        The facts with their references, in the same order.
    """
    positions: dict[str, int] = {}
    referenced: list[ReferencedFact] = []
    for index, fact in enumerate(facts):
        position = positions.get(fact.message_id, 0) + 1
        positions[fact.message_id] = position
        prefix = fact.message_id[:SHOWN_PREFIX_LENGTH]
        referenced.append(
            ReferencedFact(
                reference=f"{prefix}{POSITION_SEPARATOR}{position}",
                position=position,
                index=index,
                fact=fact,
            )
        )
    return referenced


def select_facts(facts: Sequence[Fact], references: Iterable[str]) -> list[ReferencedFact]:
    """Find the facts the athlete pointed at, all or none.

    Args:
        facts: Facts as the journal holds them, oldest first.
        references: References the athlete gave.

    Returns:
        The facts named, each once, in journal order.

    Raises:
        FactReferenceError: A reference is malformed, names no fact, or starts more than
            one message identifier.
    """
    referenced = reference_facts(facts)
    selected: dict[int, ReferencedFact] = {}
    for reference in references:
        for match in _matching(referenced, reference):
            selected[match.index] = match
    return [selected[index] for index in sorted(selected)]


def _matching(referenced: Sequence[ReferencedFact], reference: str) -> list[ReferencedFact]:
    """Find the facts one reference names.

    Args:
        referenced: Every fact with its reference.
        reference: One reference the athlete gave.

    Returns:
        The facts it names, at least one.

    Raises:
        FactReferenceError: The reference is malformed, names no fact, or its start
            fits more than one message.
    """
    prefix, separator, position_text = reference.strip().partition(POSITION_SEPARATOR)
    has_position = bool(separator)
    is_position = POSITION_DIGITS.fullmatch(position_text) is not None
    if not prefix or (has_position and not is_position):
        raise FactReferenceError(f"{reference!r} is not a reference such as {EXAMPLE_REFERENCE}")
    of_message = [item for item in referenced if item.fact.message_id.startswith(prefix)]
    messages = {item.fact.message_id for item in of_message}
    if len(messages) > 1:
        raise FactReferenceError(f"{reference!r} fits several messages: give more characters")
    matches = [
        item for item in of_message if not has_position or item.position == int(position_text)
    ]
    if not matches:
        raise FactReferenceError(f"{reference!r} names no recorded fact")
    return matches
