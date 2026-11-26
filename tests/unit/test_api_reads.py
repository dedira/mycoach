"""Tests of the read routes and of how domain errors are answered."""

import datetime as dt
import inspect
from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mycoach import errors
from mycoach.api.app import API_PREFIX, create_app
from mycoach.api.errors import ANSWERS, ErrorKind, answer_for
from mycoach.application.memory import propose_changes
from mycoach.application.settings import CONSTRAINTS_ENV
from mycoach.days import Weekday
from mycoach.errors import MyCoachError
from mycoach.facts import AthleteMessage, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.memory import PreferenceUpdate
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import prepare


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Point the server at the invented athlete of the proposal scenarios.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.

    Returns:
        A client of the application, in process.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    return TestClient(create_app())


def test_today_gives_the_load_and_the_debrief(client: TestClient) -> None:
    """What is due today comes with the load it is computed from."""
    response = client.get(f"{API_PREFIX}/today")

    assert response.status_code == HTTPStatus.OK
    assert set(response.json()) == {"summary", "debrief"}


def test_load_gives_the_summary_up_to_today(client: TestClient) -> None:
    """The load ends today, on the server's clock."""
    response = client.get(f"{API_PREFIX}/load")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["day"] == dt.datetime.now().astimezone().date().isoformat()


def test_a_week_without_a_plan_says_so(client: TestClient) -> None:
    """No plan is stored for next week: the week comes back without one."""
    response = client.get(f"{API_PREFIX}/weeks/next")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["checked"] is None


def test_an_unknown_week_is_refused(client: TestClient) -> None:
    """Only the current and the next week can be read."""
    assert client.get(f"{API_PREFIX}/weeks/last").status_code == HTTPStatus.UNPROCESSABLE_ENTITY


def test_memory_gives_the_constraints_and_the_pending_proposals(
    client: TestClient, tmp_path: Path
) -> None:
    """A proposal waiting for the athlete is listed with the constraints."""
    update = PreferenceUpdate(long_run_weekdays=None, rest_weekdays=[Weekday.FRIDAY])
    now = dt.datetime.now().astimezone()
    (outcome,) = propose_changes([update], "message-1", now)
    assert outcome.proposal is not None

    response = client.get(f"{API_PREFIX}/memory")

    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert [p["proposal_id"] for p in body["pending"]] == [outcome.proposal.proposal_id]
    assert "weekly_commitments" in body["constraints"]


def test_facts_give_each_fact_with_its_reference(client: TestClient, tmp_path: Path) -> None:
    """A recorded fact comes back with the reference the athlete would use to remove it."""
    data_dir = tmp_path / "data"
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    message = AthleteMessage(
        message_id="812bd20b-0000", received_at=dt.datetime(2030, 1, 2, tzinfo=dt.UTC), text="x"
    )
    journal.record_message(message)
    journal.record_facts(
        [UnavailabilityFact(message_id=message.message_id, day=dt.date(2030, 1, 3))]
    )

    response = client.get(f"{API_PREFIX}/facts")

    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert [fact["reference"] for fact in body["facts"]] == ["812bd20b/1"]
    assert list(body["messages"]) == [message.message_id]


def test_a_file_that_cannot_be_read_is_a_configuration_problem(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing constraints file is answered with the error, not a bare server error."""
    monkeypatch.setenv(CONSTRAINTS_ENV, str(tmp_path / "missing.json"))

    response = client.get(f"{API_PREFIX}/memory")

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.json()["kind"] == ErrorKind.CONFIGURATION
    assert "missing.json" in response.json()["detail"]


def test_every_domain_error_is_answered_on_purpose() -> None:
    """Each class of the error hierarchy has its own answer, so none falls back by chance."""
    domain_errors = {
        member
        for _, member in inspect.getmembers(errors, inspect.isclass)
        if issubclass(member, MyCoachError)
    }

    assert domain_errors == set(ANSWERS)


@pytest.mark.parametrize(
    ("error", "status", "kind"),
    [
        (errors.MemoryReferenceError("x"), HTTPStatus.NOT_FOUND, ErrorKind.NOT_FOUND),
        (errors.JournalChangedError("x"), HTTPStatus.CONFLICT, ErrorKind.CONFLICT),
        (errors.WriteLockTimeoutError("x"), HTTPStatus.SERVICE_UNAVAILABLE, ErrorKind.BUSY),
        (
            errors.LanguageModelBudgetError("x"),
            HTTPStatus.SERVICE_UNAVAILABLE,
            ErrorKind.BUDGET_SPENT,
        ),
        (errors.LanguageModelAnswerError("x"), HTTPStatus.BAD_GATEWAY, ErrorKind.UPSTREAM),
    ],
)
def test_domain_errors_map_to_what_the_athlete_can_do(
    error: MyCoachError, status: HTTPStatus, kind: ErrorKind
) -> None:
    """Not found, conflict, busy, budget spent and a failing provider each say what to do."""
    answer = answer_for(error)

    assert (answer.status, answer.kind) == (status, kind)
