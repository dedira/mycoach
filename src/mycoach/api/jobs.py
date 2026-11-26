"""Routes of the jobs: start a slow operation, then poll it until it ends.

Starting answers at once with the job; the client polls it by its identifier, or reads
the latest one of its kind after closing the screen. Starting one while another of its
kind runs answers the running one, so a double tap starts nothing twice. The jobs of the
application live in one runner, created with it.
"""

import uuid
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict

from mycoach.api.errors import Problem, job_problem
from mycoach.application.jobs import (
    JobRunner,
    JobStatus,
    WeekProposalJob,
    latest_week_proposal,
    start_week_proposal,
    week_proposal_job,
)
from mycoach.application.plans import WeekProposal


def _problems(*answers: tuple[HTTPStatus, str]) -> dict[int | str, dict[str, Any]]:
    """Describe error answers for the OpenAPI document.

    Args:
        answers: Each status and what it means.

    Returns:
        The answers, each with a `Problem` body.
    """
    return {status.value: {"model": Problem, "description": text} for status, text in answers}


BUSY = (HTTPStatus.SERVICE_UNAVAILABLE, "Another write held the lock too long: try again")
"""Answer when the job cannot be recorded because the write lock stays taken."""

FAILED = (HTTPStatus.INTERNAL_SERVER_ERROR, "The server cannot read or write its files, or failed")
"""Answer when the server cannot record or read the job."""

START_ERRORS = _problems(BUSY, FAILED)
"""Error answers of starting a job."""

POLL_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No week proposal has this identifier"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The path does not hold a whole identifier"),
    BUSY,
    FAILED,
)
"""Error answers of polling a job."""

LATEST_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No week was proposed through the API yet"),
    BUSY,
    FAILED,
)
"""Error answers of reading the latest job."""


class WeekProposalJobAnswer(BaseModel):
    """A job proposing next week, as the client polls it.

    Attributes:
        job_id: Its identifier, to poll it.
        status: Where it is: running, succeeded or failed.
        started_at: When it started, with the time zone.
        finished_at: When it ended, None while it runs.
        result: The proposal and the week stored, once it succeeded; a week may still
            be refused when an input changed meanwhile, as `result.refused` says.
        failure: Why it failed, once it failed, as any error answer says it.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    status: JobStatus
    started_at: AwareDatetime
    finished_at: AwareDatetime | None
    result: WeekProposal | None
    failure: Problem | None


def job_routes() -> APIRouter:
    """Build the routes of the jobs.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    router.add_api_route(
        "/week-proposals",
        start_next_week_proposal,
        methods=["POST"],
        status_code=HTTPStatus.ACCEPTED,
        response_model=WeekProposalJobAnswer,
        responses=START_ERRORS,
    )
    router.add_api_route(
        "/week-proposals/latest",
        read_latest_week_proposal,
        methods=["GET"],
        response_model=WeekProposalJobAnswer,
        responses=LATEST_ERRORS,
    )
    router.add_api_route(
        "/week-proposals/{job_id}",
        read_week_proposal,
        methods=["GET"],
        response_model=WeekProposalJobAnswer,
        responses=POLL_ERRORS,
    )
    return router


def start_next_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Start proposing next week; the model may work for minutes.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, running, or the one already running.
    """
    return _answer(start_week_proposal(runner_of(request)))


def read_latest_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Read the week proposal that started last, to resume a screen closed meanwhile.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, running or ended.
    """
    return _answer(latest_week_proposal(runner_of(request)))


def read_week_proposal(job_id: uuid.UUID, request: Request) -> WeekProposalJobAnswer:
    """Poll a job proposing next week.

    Args:
        job_id: The job's identifier, as starting it gave it.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _answer(week_proposal_job(runner_of(request), str(job_id)))


def runner_of(request: Request) -> JobRunner:
    """Find the jobs of the application that serves a request.

    Args:
        request: The request.

    Returns:
        The application's runner.
    """
    runner: JobRunner = request.app.state.runner
    return runner


def _answer(job: WeekProposalJob) -> WeekProposalJobAnswer:
    """Turn a job into its answer, saying why it failed as any error answer does.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    failure = (
        None if job.failure is None else job_problem(job.failure.error_type, job.failure.detail)
    )
    return WeekProposalJobAnswer(
        job_id=job.job_id,
        status=job.status,
        started_at=job.started_at,
        finished_at=job.finished_at,
        result=job.result,
        failure=failure,
    )
