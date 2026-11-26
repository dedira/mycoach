"""Tests of the job routes, with the recorded answers of the model."""

import time
from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path

import pytest
import time_machine
from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX, create_app
from mycoach.api.errors import ErrorKind
from mycoach.application.jobs import RUNNER
from mycoach.application.model import API_KEY_ENV
from mycoach.job_store import JobStatus
from tests.fixtures.planning_scenario import (
    ATHLETE_TIME_ZONE,
    PLACEHOLDER_KEY,
    SCENARIO_NOON,
    prepare,
)
from tests.fixtures.simulated_mistral import SimulatedMistral, simulate_mistral

WAIT_SECONDS = 30.0
"""How long a test waits for a job, far more than the replayed proposal needs."""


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

    Args:
        tmp_path: Temporary folder.
        monkeypatch: Pytest helper to change the environment.
        mistral: The simulated Mistral.

    Yields:
        A client of the application, in process.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    with pytest.MonkeyPatch.context() as time_zone:
        time_zone.setenv("TZ", ATHLETE_TIME_ZONE)
        time.tzset()
        with time_machine.travel(SCENARIO_NOON, tick=False):
            yield TestClient(create_app())
    time.tzset()


def _ended(client: TestClient, job_id: str) -> dict[str, object]:
    """Wait for a job to end, then poll it as a client would.

    Args:
        client: The API client.
        job_id: The job's identifier.

    Returns:
        The job, as polled.
    """
    RUNNER.wait(job_id, WAIT_SECONDS)
    response = client.get(f"{API_PREFIX}/week-proposals/{job_id}")
    assert response.status_code == HTTPStatus.OK
    job: dict[str, object] = response.json()
    return job


def test_a_week_proposal_runs_as_a_job_and_stores_the_week(athlete: TestClient) -> None:
    """Starting answers at once; once the model answered, the job holds the week stored."""
    response = athlete.post(f"{API_PREFIX}/week-proposals")

    assert response.status_code == HTTPStatus.ACCEPTED
    started = response.json()
    assert started["status"] in {JobStatus.RUNNING, JobStatus.SUCCEEDED}

    job = _ended(athlete, started["job_id"])

    assert job["status"] == JobStatus.SUCCEEDED
    assert job["failure"] is None
    week = athlete.get(f"{API_PREFIX}/weeks/next").json()
    assert week["checked"]["stored"]["version"] == 1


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


def test_an_unknown_job_is_not_found(athlete: TestClient) -> None:
    """A whole identifier that no job has is not found; anything else is invalid."""
    unknown = athlete.get(f"{API_PREFIX}/week-proposals/00000000-0000-4000-8000-000000000001")
    invalid = athlete.get(f"{API_PREFIX}/week-proposals/not-a-job")

    assert unknown.status_code == HTTPStatus.NOT_FOUND
    assert invalid.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
