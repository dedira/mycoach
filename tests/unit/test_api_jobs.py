"""Tests of the job routes, with the recorded answers of the model."""

import datetime as dt
import time
from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path
from typing import Any, cast

import pytest
import time_machine
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX, create_app
from mycoach.api.errors import HIDDEN_DETAIL, ErrorKind, Problem, ProblemCode
from mycoach.application.fetching import API_KEY_ENV as GARMIN_KEY_ENV
from mycoach.application.jobs import JobKind, JobRunner, JobStatus
from mycoach.application.model import API_KEY_ENV
from mycoach.facts import AthleteMessage, MessageOutcome, ProcessingOutcome
from mycoach.job_store import LocalJobStore, StoredJob
from mycoach.journal import LocalJournal
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import (
    ATHLETE_TIME_ZONE,
    PLACEHOLDER_KEY,
    SCENARIO_NOON,
    prepare,
)
from tests.fixtures.simulated_mistral import SimulatedMistral, simulate_mistral

WAIT_SECONDS = 30.0
"""How long a test waits for a job, far more than the replayed proposal needs."""

ORPHAN_ID = "00000000-0000-4000-8000-000000000001"
"""Identifier of a job left running by a server that stopped."""


@pytest.fixture
def mistral(monkeypatch: pytest.MonkeyPatch) -> SimulatedMistral:
    """Answer every model request with its recorded answer.

    Args:
        monkeypatch: Pytest helper to replace the transport.

    Returns:
        The simulated Mistral.
    """
    return simulate_mistral(monkeypatch)


@pytest.fixture
def athlete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mistral: SimulatedMistral
) -> Iterator[TestClient]:
    """Point the server at the invented athlete, on the day the proposal was recorded.

    Every job has ended before the environment and the simulated model are restored, so
    no job reads the real data or calls the real model.

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.
        mistral: The simulated Mistral.

    Yields:
        A client of a new application, in process.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    client = TestClient(create_app())
    with pytest.MonkeyPatch.context() as time_zone:
        time_zone.setenv("TZ", ATHLETE_TIME_ZONE)
        time.tzset()
        try:
            with time_machine.travel(SCENARIO_NOON, tick=False):
                yield client
        finally:
            assert _runner(client).join_all(WAIT_SECONDS), "a job still runs"
    time.tzset()


def _runner(client: TestClient) -> JobRunner:
    """Find the jobs of the application under test.

    Args:
        client: A client of the application.

    Returns:
        Its runner.
    """
    runner: JobRunner = cast(FastAPI, client.app).state.runner
    return runner


def _ended(client: TestClient, job_id: str) -> dict[str, object]:
    """Wait for the jobs to end, then poll one as a client would.

    Args:
        client: The API client.
        job_id: The job's identifier.

    Returns:
        The job, as polled.
    """
    assert _runner(client).join_all(WAIT_SECONDS)
    response = client.get(f"{API_PREFIX}/week-proposals/{job_id}")
    assert response.status_code == HTTPStatus.OK
    job: dict[str, object] = response.json()
    return job


def test_a_week_proposal_runs_as_a_job_and_stores_the_week(athlete: TestClient) -> None:
    """Starting answers at once; once the model answered, the job holds the week stored."""
    response = athlete.post(f"{API_PREFIX}/week-proposals")

    assert response.status_code == HTTPStatus.ACCEPTED
    started = response.json()
    assert started["status"] == JobStatus.QUEUED

    job = _ended(athlete, started["job_id"])

    assert job["status"] == JobStatus.SUCCEEDED
    assert job["failure"] is None
    week = athlete.get(f"{API_PREFIX}/weeks/next").json()
    assert week["checked"]["stored"]["version"] == 1


def test_the_latest_proposal_is_found_without_its_identifier(athlete: TestClient) -> None:
    """A screen reopened after the job ended finds it again; before any, there is none."""
    assert athlete.get(f"{API_PREFIX}/week-proposals/latest").status_code == HTTPStatus.NOT_FOUND
    started = athlete.post(f"{API_PREFIX}/week-proposals").json()
    _ended(athlete, started["job_id"])

    latest = athlete.get(f"{API_PREFIX}/week-proposals/latest")

    assert latest.status_code == HTTPStatus.OK
    assert (latest.json()["job_id"], latest.json()["status"]) == (
        started["job_id"],
        JobStatus.SUCCEEDED,
    )


def test_a_failed_proposal_says_why_as_any_error(
    athlete: TestClient, mistral: SimulatedMistral
) -> None:
    """The model cannot be reached: the job fails with a problem the app can act on."""
    mistral.is_unavailable = True

    started = athlete.post(f"{API_PREFIX}/week-proposals").json()
    job = _ended(athlete, started["job_id"])

    assert job["status"] == JobStatus.FAILED
    failure = job["failure"]
    assert isinstance(failure, dict)
    assert failure["kind"] == ErrorKind.UNAVAILABLE


def test_a_bug_in_a_job_keeps_its_message_on_the_server(
    athlete: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure that is not a domain error is internal, its message hidden."""

    def fail() -> None:
        """Fail as a bug would.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("secret detail")

    monkeypatch.setattr("mycoach.application.jobs.propose_next_week", fail)

    started = athlete.post(f"{API_PREFIX}/week-proposals").json()
    job = _ended(athlete, started["job_id"])

    assert job["failure"] == Problem(
        kind=ErrorKind.INTERNAL, code=ProblemCode.INTERNAL, detail=HIDDEN_DETAIL[ErrorKind.INTERNAL]
    ).model_dump(mode="json")


def test_a_proposal_left_by_a_stopped_server_can_be_started_again(
    athlete: TestClient, tmp_path: Path
) -> None:
    """The job left running is failed as unavailable, and a new one starts."""
    data_dir = tmp_path / "data"
    LocalJobStore(data_dir, WriteLock(data_dir)).save(
        StoredJob(
            job_id=ORPHAN_ID,
            kind=JobKind.WEEK_PROPOSAL,
            status=JobStatus.RUNNING,
            asked_at=dt.datetime(2030, 1, 13, 11, tzinfo=dt.UTC),
            finished_at=None,
            result=None,
            error_type=None,
            error=None,
        )
    )

    orphan = athlete.get(f"{API_PREFIX}/week-proposals/{ORPHAN_ID}").json()
    started = athlete.post(f"{API_PREFIX}/week-proposals").json()
    _ended(athlete, started["job_id"])

    assert orphan["status"] == JobStatus.FAILED
    assert orphan["failure"]["kind"] == ErrorKind.UNAVAILABLE
    assert started["job_id"] != ORPHAN_ID


def test_an_unknown_job_is_not_found(athlete: TestClient) -> None:
    """A whole identifier that no job has is not found; anything else is invalid."""
    unknown = athlete.get(f"{API_PREFIX}/week-proposals/{ORPHAN_ID}")
    invalid = athlete.get(f"{API_PREFIX}/week-proposals/not-a-job")

    assert unknown.status_code == HTTPStatus.NOT_FOUND
    assert invalid.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


MESSAGE_ID = "00000000-0000-4000-8000-000000000010"
"""Identifier the app gives the message it sends."""

TIME_BASED_ID = "00000000-0000-1000-8000-000000000010"
"""A version 1 UUID, built from a clock, not drawn at random."""


def test_a_message_is_saved_at_once_and_processed_later(
    athlete: TestClient, tmp_path: Path, mistral: SimulatedMistral
) -> None:
    """Sending answers at once, the message already saved; sending it again answers its job."""
    mistral.is_unavailable = True
    body = {"message_id": MESSAGE_ID, "text": "Pas dispo samedi"}

    first = athlete.post(f"{API_PREFIX}/messages", json=body)
    again = athlete.post(f"{API_PREFIX}/messages", json=body)
    data_dir = tmp_path / "data"
    saved = [m.message_id for m in LocalJournal(data_dir, WriteLock(data_dir)).messages()]
    assert _runner(athlete).join_all(WAIT_SECONDS)
    message = athlete.get(f"{API_PREFIX}/messages/{MESSAGE_ID}").json()

    assert first.status_code == HTTPStatus.ACCEPTED
    assert again.json()["job_id"] == first.json()["job_id"] == MESSAGE_ID
    assert saved == [MESSAGE_ID]
    assert message["status"] == JobStatus.SUCCEEDED
    assert message["result"]["outcome"] == ProcessingOutcome.RETRY_LATER


@pytest.mark.parametrize(
    ("message_id", "text"),
    [(MESSAGE_ID, ""), (MESSAGE_ID, "   "), (TIME_BASED_ID, "Pas dispo samedi")],
)
def test_an_invalid_message_is_refused_and_not_saved(
    athlete: TestClient, tmp_path: Path, message_id: str, text: str
) -> None:
    """An empty text, or an identifier not drawn at random, is invalid; nothing is saved."""
    response = athlete.post(f"{API_PREFIX}/messages", json={"message_id": message_id, "text": text})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    data_dir = tmp_path / "data"
    assert LocalJournal(data_dir, WriteLock(data_dir)).messages() == []


def test_a_message_left_queued_by_a_stopped_server_is_processed_once_seen(
    athlete: TestClient, tmp_path: Path, mistral: SimulatedMistral
) -> None:
    """The message was saved before the server stopped: it is queued again, not lost."""
    mistral.is_unavailable = True
    data_dir = tmp_path / "data"
    LocalJournal(data_dir, WriteLock(data_dir)).record_message(
        AthleteMessage(message_id=MESSAGE_ID, received_at=SCENARIO_NOON, text="Pas dispo samedi")
    )
    LocalJobStore(data_dir, WriteLock(data_dir)).save(
        StoredJob(
            job_id=MESSAGE_ID,
            kind=JobKind.MESSAGE,
            status=JobStatus.QUEUED,
            asked_at=SCENARIO_NOON,
            finished_at=None,
            result=None,
            error_type=None,
            error=None,
        )
    )

    seen = athlete.get(f"{API_PREFIX}/messages/{MESSAGE_ID}").json()
    message = _ended_message(athlete)

    assert seen["status"] == JobStatus.QUEUED
    assert message["status"] == JobStatus.SUCCEEDED
    assert message["result"]["outcome"] == ProcessingOutcome.RETRY_LATER


def _ended_message(client: TestClient) -> dict[str, Any]:
    """Wait for the jobs to end, then poll the message.

    Args:
        client: The API client.

    Returns:
        The message's job.
    """
    assert _runner(client).join_all(WAIT_SECONDS)
    job: dict[str, Any] = client.get(f"{API_PREFIX}/messages/{MESSAGE_ID}").json()
    return job


def test_a_fetch_without_a_key_fails_as_a_configuration_problem(
    athlete: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no key for the activity platform, the fetch fails and says nothing of the server."""
    monkeypatch.delenv(GARMIN_KEY_ENV, raising=False)

    started = athlete.post(f"{API_PREFIX}/fetches")
    assert _runner(athlete).join_all(WAIT_SECONDS)
    latest = athlete.get(f"{API_PREFIX}/fetches/latest").json()

    assert started.status_code == HTTPStatus.ACCEPTED
    assert latest["job_id"] == started.json()["job_id"]
    assert latest["status"] == JobStatus.FAILED
    assert latest["failure"] == Problem(
        kind=ErrorKind.CONFIGURATION,
        code=ProblemCode.CONFIGURATION,
        detail=HIDDEN_DETAIL[ErrorKind.CONFIGURATION],
    ).model_dump(mode="json")


def test_a_fetch_whose_first_day_comes_after_its_last_is_refused(athlete: TestClient) -> None:
    """Days in the wrong order are refused before any job is asked for."""
    answer = athlete.post(
        f"{API_PREFIX}/fetches", json={"since": "2026-03-10", "until": "2026-03-01"}
    )

    assert answer.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert answer.json()["kind"] == ErrorKind.INVALID
    assert athlete.get(f"{API_PREFIX}/fetches/latest").status_code == HTTPStatus.NOT_FOUND


def test_a_message_already_processed_is_not_processed_again(
    athlete: TestClient, tmp_path: Path, mistral: SimulatedMistral
) -> None:
    """A processed message whose job is gone is refused, and nothing is recorded twice."""
    data_dir = tmp_path / "data"
    journal = LocalJournal(data_dir, WriteLock(data_dir))
    journal.record_message(
        AthleteMessage(message_id=MESSAGE_ID, received_at=SCENARIO_NOON, text="Pas dispo samedi")
    )
    journal.record_outcome(
        MessageOutcome(message_id=MESSAGE_ID, outcome=ProcessingOutcome.UNDERSTOOD)
    )

    athlete.post(f"{API_PREFIX}/messages", json={"message_id": MESSAGE_ID, "text": "Pas dispo"})
    message = _ended_message(athlete)

    assert message["status"] == JobStatus.FAILED
    assert message["failure"]["kind"] == ErrorKind.CONFLICT
    assert len(journal.messages()) == len(journal.outcomes()) == 1
    assert mistral.requests == 0
