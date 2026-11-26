"""Tests of the quick write routes: deciding memory proposals and removing facts."""

import datetime as dt
from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX
from mycoach.api.errors import ErrorKind
from mycoach.application.memory import MemoryProposal, propose_changes
from mycoach.constraints import AthleteConstraints
from mycoach.days import Weekday
from mycoach.facts import AthleteMessage, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.memory import PreferenceUpdate
from mycoach.write_lock import WriteLock

MESSAGE = AthleteMessage(
    message_id="812bd20b-0000", received_at=dt.datetime(2030, 1, 2, tzinfo=dt.UTC), text="x"
)
"""An invented message, whose facts are referenced as `812bd20b/1` and so on."""


def _proposal() -> MemoryProposal:
    """Propose to rest on Friday, a change that fits the invented athlete.

    Returns:
        The pending proposal.
    """
    update = PreferenceUpdate(long_run_weekdays=None, rest_weekdays=[Weekday.FRIDAY])
    (outcome,) = propose_changes([update], "message-1", dt.datetime.now().astimezone())
    assert outcome.proposal is not None
    return outcome.proposal


def _record_two_facts(tmp_path: Path) -> list[UnavailabilityFact]:
    """Record two facts of one message.

    Args:
        tmp_path: Folder the invented athlete was prepared in.

    Returns:
        The facts, in order.
    """
    data_dir = tmp_path / "data"
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    facts = [
        UnavailabilityFact(message_id=MESSAGE.message_id, day=dt.date(2030, 1, day))
        for day in (3, 4)
    ]
    journal.record_message(MESSAGE)
    journal.record_facts(facts)
    return facts


def test_an_accepted_proposal_is_remembered(client: TestClient, tmp_path: Path) -> None:
    """Accepting writes the change to the memory and closes the proposal."""
    proposal = _proposal()

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/accept")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["proposal_id"] == proposal.proposal_id
    constraints = AthleteConstraints.load(tmp_path / "constraints.json")
    assert constraints.preferences.rest_weekdays == [Weekday.FRIDAY]
    assert client.get(f"{API_PREFIX}/memory").json()["pending"] == []


def test_a_rejected_proposal_changes_nothing(client: TestClient, tmp_path: Path) -> None:
    """Rejecting closes the proposal and leaves the memory as it was."""
    before = (tmp_path / "constraints.json").read_text(encoding="utf-8")
    proposal = _proposal()

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/reject")

    assert response.status_code == HTTPStatus.OK
    assert (tmp_path / "constraints.json").read_text(encoding="utf-8") == before
    assert client.get(f"{API_PREFIX}/memory").json()["pending"] == []


def test_a_decided_proposal_cannot_be_decided_again(client: TestClient) -> None:
    """A proposal already rejected is no longer pending: accepting it is not found."""
    proposal = _proposal()
    client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/reject")

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/accept")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["kind"] == ErrorKind.NOT_FOUND


def test_removed_facts_leave_the_list(client: TestClient, tmp_path: Path) -> None:
    """The fact named is removed and returned; the other one stays."""
    first, second = _record_two_facts(tmp_path)

    response = client.post(f"{API_PREFIX}/facts/removals", json={"references": ["812bd20b/2"]})

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"facts": [second.model_dump(mode="json")]}
    listed = client.get(f"{API_PREFIX}/facts").json()["facts"]
    assert [item["fact"] for item in listed] == [first.model_dump(mode="json")]


def test_an_unknown_reference_removes_nothing(client: TestClient, tmp_path: Path) -> None:
    """One reference that names nothing stops the whole removal."""
    _record_two_facts(tmp_path)

    response = client.post(
        f"{API_PREFIX}/facts/removals", json={"references": ["812bd20b/1", "ffffffff/1"]}
    )

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["kind"] == ErrorKind.NOT_FOUND
    assert len(client.get(f"{API_PREFIX}/facts").json()["facts"]) == 2


def test_a_removal_must_name_a_fact(client: TestClient) -> None:
    """An empty list of references is refused before anything is read."""
    response = client.post(f"{API_PREFIX}/facts/removals", json={"references": []})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["kind"] == ErrorKind.INVALID
