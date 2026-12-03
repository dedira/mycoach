"""The product as its clients reach it: the API, served in the test's process.

Every scenario drives the product through its HTTP routes, as the web app does. The
application runs in the test's process, so the services a scenario replaces at their real
address (the activity source, the model) and the frozen day apply to it too. A slow
operation is a job: it is asked for, then polled through its route until it ends.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX, create_app
from mycoach.application.jobs import JobRunner
from mycoach.job_store import JobStatus

ENDED = frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED})
"""Statuses after which a job no longer changes."""

POLL_SECONDS = 0.02
"""Wait between two polls of a job."""

MAX_POLLS = 3000
"""Polls before a job counts as stuck: a minute, far more than a replayed job needs.
Counted in polls, not seconds, since a scenario may freeze the clock."""

TODAY = "/today"
"""Route of what is due today."""

LOAD = "/load"
"""Route of the training load."""

WATER_POLO_SESSIONS = "/water-polo/sessions"
"""Route adding a water-polo session."""

FACTS = "/facts"
"""Route of the recorded facts."""

FACT_REMOVALS = "/facts/removals"
"""Route removing recorded facts."""

MEMORY = "/memory"
"""Route of what the coach remembers."""

ACCEPT_PROPOSAL = "/memory/proposals/{proposal_id}/accept"
"""Route accepting a proposal to remember, by its identifier."""

CURRENT_WEEK = "/weeks/current"
"""Route of the current week's plan."""

NEXT_WEEK = "/weeks/next"
"""Route of next week's plan."""

FETCHES = "/fetches"
"""Route of the fetch jobs."""

MESSAGES = "/messages"
"""Route of the message jobs."""

WEEK_PROPOSALS = "/week-proposals"
"""Route of the jobs proposing next week."""

WEEK_REPLANS = "/week-replans"
"""Route of the jobs planning the rest of this week again."""

JOIN_SECONDS = 30.0
"""Longest wait, at the end of a scenario, for a job still running."""


class Product:
    """The product's API, for one scenario.

    Attributes:
        client: Client of the application, in process.
    """

    def __init__(self, client: TestClient) -> None:
        """Wrap a client of the application.

        Args:
            client: The client.
        """
        self.client = client

    def get(self, path: str) -> Any:
        """Read a route that must answer.

        Args:
            path: Route under the version prefix, such as `/today`.

        Returns:
            The JSON answer.
        """
        answer = self.client.get(f"{API_PREFIX}{path}")
        assert answer.status_code == HTTPStatus.OK, answer.text
        return answer.json()

    def post(self, path: str, body: Any | None = None) -> Any:
        """Write through a route that must succeed.

        Args:
            path: Route under the version prefix.
            body: JSON body, or `None` for none.

        Returns:
            The JSON answer.
        """
        answer = self.client.post(f"{API_PREFIX}{path}", json=body)
        assert answer.status_code in {HTTPStatus.OK, HTTPStatus.ACCEPTED}, answer.text
        return answer.json()

    def run_job(self, path: str, body: Any | None = None) -> dict[str, Any]:
        """Ask for a job, then poll it until it ends.

        Args:
            path: Route of its kind, such as `/fetches`.
            body: JSON body of the request, or `None` for none.

        Returns:
            The ended job, succeeded or failed.
        """
        return self.follow(path, self.post(path, body)["job_id"])

    def follow(self, path: str, job_id: str) -> dict[str, Any]:
        """Poll a job until it ends.

        Args:
            path: Route of its kind, such as `/fetches`.
            job_id: Its identifier.

        Returns:
            The ended job.
        """
        for _ in range(MAX_POLLS):
            job = cast("dict[str, Any]", self.get(f"{path}/{job_id}"))
            if job["status"] in ENDED:
                return job
            time.sleep(POLL_SECONDS)
        raise AssertionError(f"the job {job_id} of {path} did not end")


@contextmanager
def served_product() -> Iterator[Product]:
    """Build the application on the environment the scenario set, for its length.

    Yields:
        The product.

    Raises:
        AssertionError: A job still ran when the scenario ended; a scenario that already
            failed keeps its own error.
    """
    app: FastAPI = create_app()
    runner: JobRunner = app.state.runner
    with TestClient(app) as client:
        try:
            yield Product(client)
        except BaseException:
            runner.join_all(JOIN_SECONDS)
            raise
        assert runner.join_all(JOIN_SECONDS), "a job still runs after the scenario"


@pytest.fixture
def product() -> Iterator[Product]:
    """Serve the product for one scenario, built when a step first reaches it.

    pytest-bdd asks for a step's fixtures when the step runs, so the product is built
    after the given steps set the environment.

    Yields:
        The product.
    """
    with served_product() as served:
        yield served
