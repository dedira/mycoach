"""Tests of the quick write routes: deciding memory proposals and removing facts."""

import datetime as dt
import json
import os
import uuid
from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX
from mycoach.api.errors import ErrorKind
from mycoach.application.memory import MemoryProposal, propose_changes
from mycoach.application.settings import DATA_DIR_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.days import Weekday
from mycoach.facts import AthleteMessage, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.memory import PreferenceUpdate
from mycoach.memory_store import DECISIONS_FILE, MEMORY_DIR
from mycoach.sources.garmin_personal_api import SOURCE_NAME
from mycoach.store import LocalActivityStore
from mycoach.write_lock import WriteLock

MESSAGE = AthleteMessage(
    message_id="812bd20b-0000", received_at=dt.datetime(2030, 1, 2, tzinfo=dt.UTC), text="x"
)
"""An invented message, whose facts are referenced as `812bd20b/1` and so on."""

SHORT_SECONDS = 0.2
"""How long a write waits for the lock in the busy test."""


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


@pytest.mark.parametrize("action", ["accept", "reject"])
def test_deciding_twice_the_same_way_is_done_once(
    client: TestClient, tmp_path: Path, action: str
) -> None:
    """A double tap or a retry answers as the first request, and records one decision."""
    proposal = _proposal()
    url = f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/{action}"

    first, second = client.post(url), client.post(url)

    assert (first.status_code, second.status_code) == (HTTPStatus.OK, HTTPStatus.OK)
    assert first.json() == second.json()
    decisions = tmp_path / "data" / MEMORY_DIR / DECISIONS_FILE
    assert len(decisions.read_text(encoding="utf-8").splitlines()) == 1


def test_a_proposal_decided_one_way_cannot_be_decided_the_other(client: TestClient) -> None:
    """A rejected proposal cannot be accepted afterwards: that is a conflict."""
    proposal = _proposal()
    client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/reject")

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/accept")

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json()["kind"] == ErrorKind.CONFLICT


def test_a_proposal_that_no_longer_fits_is_a_conflict(client: TestClient, tmp_path: Path) -> None:
    """The memory changed since the proposal: accepting it would contradict it."""
    proposal = _proposal()
    path = tmp_path / "constraints.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["preferences"]["long_run_weekdays"] = ["friday"]
    path.write_text(json.dumps(document), encoding="utf-8")

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/accept")

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json()["kind"] == ErrorKind.CONFLICT


def test_an_unknown_proposal_is_not_found(client: TestClient) -> None:
    """A whole identifier that no proposal has is not found."""
    response = client.post(f"{API_PREFIX}/memory/proposals/{uuid.uuid4()}/accept")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["kind"] == ErrorKind.NOT_FOUND


def test_only_a_whole_identifier_names_a_proposal(client: TestClient) -> None:
    """The start of an identifier is refused, so a truncated one never decides a proposal."""
    proposal = _proposal()

    response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id[:8]}/accept")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["kind"] == ErrorKind.INVALID
    assert client.get(f"{API_PREFIX}/memory").json()["pending"] != []


def test_a_busy_lock_is_answered_without_a_server_path(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another writer holds the lock past the timeout: try again, and no path is shown."""
    data_dir = tmp_path / "data"
    proposal = _proposal()
    monkeypatch.setattr(
        "mycoach.application.memory.write_lock", lambda: WriteLock(data_dir, SHORT_SECONDS)
    )

    with WriteLock(data_dir).held():
        response = client.post(f"{API_PREFIX}/memory/proposals/{proposal.proposal_id}/accept")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.json()["kind"] == ErrorKind.BUSY
    assert str(tmp_path) not in response.json()["detail"]


def _listed(client: TestClient, position: int) -> dict[str, object]:
    """Take one fact from the list, as the app sends it back to remove it.

    Args:
        client: The API client.
        position: Its position in the list, 0 for the first.

    Returns:
        The fact and its place in the journal.
    """
    item = client.get(f"{API_PREFIX}/facts").json()["facts"][position]
    return {"index": item["index"], "fact": item["fact"]}


def test_removed_facts_leave_the_list(client: TestClient, tmp_path: Path) -> None:
    """The fact sent back is removed and returned; the other one stays."""
    first, second = _record_two_facts(tmp_path)

    response = client.post(f"{API_PREFIX}/facts/removals", json={"facts": [_listed(client, 1)]})

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"facts": [second.model_dump(mode="json")]}
    listed = client.get(f"{API_PREFIX}/facts").json()["facts"]
    assert [item["fact"] for item in listed] == [first.model_dump(mode="json")]


def test_removing_twice_never_removes_another_fact(client: TestClient, tmp_path: Path) -> None:
    """A double tap finds the next fact at the place listed: nothing more is removed."""
    _first, second = _record_two_facts(tmp_path)
    body = {"facts": [_listed(client, 0)]}

    first_answer = client.post(f"{API_PREFIX}/facts/removals", json=body)
    second_answer = client.post(f"{API_PREFIX}/facts/removals", json=body)

    assert first_answer.status_code == HTTPStatus.OK
    assert second_answer.status_code == HTTPStatus.CONFLICT
    assert second_answer.json()["kind"] == ErrorKind.CONFLICT
    listed = client.get(f"{API_PREFIX}/facts").json()["facts"]
    assert [item["fact"] for item in listed] == [second.model_dump(mode="json")]


def test_a_removal_must_name_a_fact(client: TestClient) -> None:
    """An empty list is refused before anything is read."""
    response = client.post(f"{API_PREFIX}/facts/removals", json={"facts": []})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["kind"] == ErrorKind.INVALID


def test_an_unknown_activity_is_not_found_for_removal(client: TestClient) -> None:
    """No recorded activity has the identifier: a problem of kind not found."""
    response = client.post(f"{API_PREFIX}/activities/unknown/removal")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["kind"] == ErrorKind.NOT_FOUND


def test_an_activity_removed_twice_is_removed_once(client: TestClient) -> None:
    """The second removal finds it removed already; the restore brings it back."""
    stored = LocalActivityStore(
        Path(os.environ[DATA_DIR_ENV]), SOURCE_NAME, WriteLock(Path(os.environ[DATA_DIR_ENV]))
    ).plausible_payloads()
    activity_id = str(stored[0]["activityId"])

    first = client.post(f"{API_PREFIX}/activities/{activity_id}/removal")
    again = client.post(f"{API_PREFIX}/activities/{activity_id}/removal")
    restored = client.post(f"{API_PREFIX}/activities/{activity_id}/restore")

    assert (first.status_code, again.status_code, restored.status_code) == (
        HTTPStatus.OK,
        HTTPStatus.OK,
        HTTPStatus.OK,
    )
    assert (first.json()["removed_now"], again.json()["removed_now"]) == (True, False)
