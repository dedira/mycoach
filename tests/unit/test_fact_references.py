"""Unit tests for the references the athlete uses to point at recorded facts."""

from datetime import date

import pytest

from mycoach.errors import FactReferenceError
from mycoach.fact_references import reference_facts, select_facts
from mycoach.facts import Fact, UnavailabilityFact

FIRST = "aaaa1111-0000-0000-0000-000000000000"
"""An invented message identifier."""

SECOND = "bbbb2222-0000-0000-0000-000000000000"
"""Another invented message identifier."""

TWIN = "aaaa1111-9999-0000-0000-000000000000"
"""A message identifier whose shown start is the same as `FIRST`."""


def _facts(*message_ids: str) -> list[Fact]:
    """Build one fact per message identifier, in order.

    Args:
        message_ids: Message of each fact.

    Returns:
        The facts.
    """
    return [
        UnavailabilityFact(message_id=message_id, day=date(2030, 1, day))
        for day, message_id in enumerate(message_ids, 1)
    ]


def test_positions_count_within_each_message() -> None:
    """Each fact is numbered from 1 within its message, whatever comes between."""
    referenced = reference_facts(_facts(FIRST, SECOND, FIRST))

    assert [item.reference for item in referenced] == ["aaaa1111/1", "bbbb2222/1", "aaaa1111/2"]
    assert [item.index for item in referenced] == [0, 1, 2]


def test_message_alone_names_all_its_facts() -> None:
    """A reference without position names every fact of the message, in journal order."""
    selected = select_facts(_facts(FIRST, SECOND, FIRST), ["aaaa1111"])

    assert [item.index for item in selected] == [0, 2]


def test_each_fact_is_selected_once() -> None:
    """Naming a fact twice, or by its message and its position, removes it once."""
    selected = select_facts(_facts(FIRST, SECOND), ["aaaa1111/1", "aaaa", " bbbb2222/1 "])

    assert [item.index for item in selected] == [0, 1]


@pytest.mark.parametrize(
    "reference", ["cccc", "aaaa1111/3", "aaaa1111/x", "/1", "", "aaaa1111/\u00b2", "aaaa1111/0"]
)
def test_reference_naming_nothing_is_refused(reference: str) -> None:
    """A malformed reference, or one that names no fact, removes nothing."""
    with pytest.raises(FactReferenceError):
        select_facts(_facts(FIRST, FIRST), ["aaaa1111/1", reference])


def test_start_shared_by_two_messages_is_refused() -> None:
    """A start that fits two messages is refused, and more characters tell them apart."""
    facts = _facts(FIRST, TWIN)

    with pytest.raises(FactReferenceError):
        select_facts(facts, ["aaaa1111/1"])
    assert [item.index for item in select_facts(facts, ["aaaa1111-9/1"])] == [1]
