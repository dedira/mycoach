"""Routes of the jobs: ask for a slow operation, then poll it until it ends.

Asking answers at once with the job; the client polls it by its identifier, or reads the
latest one of its kind after closing the screen. A week proposal or a fetch asked for
again while one is pending answers that one; a message is named by the identifier the
client gives it, so sending it again answers its job. The jobs of the application live in
one runner, created with it.
"""

import datetime as dt
import uuid
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from mycoach.activities import Activity
from mycoach.api.errors import Problem, job_problem
from mycoach.application.fetching import FetchedActivities
from mycoach.application.jobs import (
    JobKind,
    JobRunner,
    JobStatus,
    TypedJob,
    job_of,
    latest_job_of,
    send_message_job,
    start_fetch,
    start_week_proposal,
)
from mycoach.application.memory import ProposalOutcome
from mycoach.application.messages import MessageResult
from mycoach.application.plans import WeekProposal
from mycoach.facts import AthleteMessage, Fact, ProcessingOutcome
from mycoach.memory import MemoryUpdate
from mycoach.quality import QualityIssue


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

NOT_AN_IDENTIFIER = (HTTPStatus.UNPROCESSABLE_ENTITY, "The identifier is not a whole UUID")
"""Answer when a job or message identifier is not a UUID."""

START_ERRORS = _problems(BUSY, FAILED)
"""Error answers of asking for a week proposal or a fetch."""

SEND_ERRORS = _problems(
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body holds no whole identifier or no text"),
    BUSY,
    FAILED,
)
"""Error answers of sending a message."""

POLL_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No job of this kind has this identifier"),
    NOT_AN_IDENTIFIER,
    BUSY,
    FAILED,
)
"""Error answers of polling a job."""

LATEST_ERRORS = _problems(
    (HTTPStatus.NOT_FOUND, "No job of this kind was asked for yet"),
    BUSY,
    FAILED,
)
"""Error answers of reading the latest job of a kind."""


class JobAnswer(BaseModel):
    """What every job answer holds, whatever its operation.

    Attributes:
        job_id: Its identifier, to poll it.
        status: Where it is: queued, running, succeeded or failed.
        started_at: When it was asked for, with the server's time zone.
        finished_at: When it ended, None until then.
        failure: Why it failed, once it failed, as any error answer says it.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    status: JobStatus
    started_at: AwareDatetime
    finished_at: AwareDatetime | None
    failure: Problem | None


class WeekProposalJobAnswer(JobAnswer):
    """A job proposing next week.

    Attributes:
        result: The proposal and the week stored, once it succeeded; a week may still
            be refused when an input changed meanwhile, as `result.refused` says.
    """

    result: WeekProposal | None


class MessageReply(BaseModel):
    """What came of a message, as the app shows it.

    Attributes:
        message: The message, as saved.
        outcome: How its processing ended: understood, or what the athlete can do.
        facts: The facts recorded from it.
        memory_updates: The changes to the memory it states.
        proposals: What happened to each change.
        proposals_failed: True when no change could be proposed, the server log says why.
    """

    model_config = ConfigDict(frozen=True)

    message: AthleteMessage
    outcome: ProcessingOutcome
    facts: list[Fact]
    memory_updates: list[MemoryUpdate]
    proposals: list[ProposalOutcome]
    proposals_failed: bool


class MessageJobAnswer(JobAnswer):
    """A job processing one message.

    Attributes:
        result: What came of the message, once it was processed.
    """

    result: MessageReply | None


class FetchReply(BaseModel):
    """What a fetch brought, as the app shows it.

    Attributes:
        since: First day fetched.
        until: Last day fetched.
        activities: The activities fetched.
        issues: The quality issues of each activity set aside, by its identifier.
    """

    model_config = ConfigDict(frozen=True)

    since: dt.date
    until: dt.date
    activities: list[Activity]
    issues: dict[str, list[QualityIssue]]


class FetchJobAnswer(JobAnswer):
    """A job fetching the activities of the default window.

    Attributes:
        result: What was fetched, once it succeeded.
    """

    result: FetchReply | None


class MessageSent(BaseModel):
    """A message the athlete sends.

    Attributes:
        message_id: An identifier the app gives it, a UUID, so sending it again, after a
            lost answer for instance, answers the same job.
        text: The athlete's words.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: uuid.UUID
    text: str = Field(min_length=1)


def job_routes() -> APIRouter:
    """Build the routes of the jobs.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    for path, start, read_latest, read, answer, start_errors in (
        (
            "/week-proposals",
            start_next_week_proposal,
            read_latest_week_proposal,
            read_week_proposal,
            WeekProposalJobAnswer,
            START_ERRORS,
        ),
        (
            "/fetches",
            start_activity_fetch,
            read_latest_fetch,
            read_fetch,
            FetchJobAnswer,
            START_ERRORS,
        ),
        (
            "/messages",
            send_message,
            read_latest_message,
            read_message,
            MessageJobAnswer,
            SEND_ERRORS,
        ),
    ):
        router.add_api_route(
            path,
            start,
            methods=["POST"],
            status_code=HTTPStatus.ACCEPTED,
            response_model=answer,
            responses=start_errors,
        )
        router.add_api_route(
            f"{path}/latest",
            read_latest,
            methods=["GET"],
            response_model=answer,
            responses=LATEST_ERRORS,
        )
        router.add_api_route(
            f"{path}/{{job_id}}",
            read,
            methods=["GET"],
            response_model=answer,
            responses=POLL_ERRORS,
        )
    return router


def start_next_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Ask for next week; the model may work for minutes.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, or the one already queued or running.
    """
    return _week_proposal(start_week_proposal(runner_of(request)))


def read_latest_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Read the week proposal asked for last, to resume a screen closed meanwhile.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _week_proposal(latest_job_of(runner_of(request), JobKind.WEEK_PROPOSAL, WeekProposal))


def read_week_proposal(job_id: uuid.UUID, request: Request) -> WeekProposalJobAnswer:
    """Poll a job proposing next week.

    Args:
        job_id: The job's identifier.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    job = job_of(runner_of(request), JobKind.WEEK_PROPOSAL, str(job_id), WeekProposal)
    return _week_proposal(job)


def start_activity_fetch(request: Request) -> FetchJobAnswer:
    """Ask for the activities of the last 28 days from the activity platform.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, or the one already queued or running.
    """
    return _fetch(start_fetch(runner_of(request)))


def read_latest_fetch(request: Request) -> FetchJobAnswer:
    """Read the fetch asked for last.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _fetch(latest_job_of(runner_of(request), JobKind.FETCH, FetchedActivities))


def read_fetch(job_id: uuid.UUID, request: Request) -> FetchJobAnswer:
    """Poll a fetch.

    Args:
        job_id: The job's identifier.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _fetch(job_of(runner_of(request), JobKind.FETCH, str(job_id), FetchedActivities))


def send_message(sent: MessageSent, request: Request) -> MessageJobAnswer:
    """Send a message: it is saved at once, then processed after the ones before it.

    Args:
        sent: The message.
        request: The request, for the application's jobs.

    Returns:
        The job of the message, named by its identifier.
    """
    return _message(send_message_job(runner_of(request), str(sent.message_id), sent.text))


def read_latest_message(request: Request) -> MessageJobAnswer:
    """Read the message sent last.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _message(latest_job_of(runner_of(request), JobKind.MESSAGE, MessageResult))


def read_message(job_id: uuid.UUID, request: Request) -> MessageJobAnswer:
    """Poll a message by its identifier.

    Args:
        job_id: The message's identifier, as the app gave it.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _message(job_of(runner_of(request), JobKind.MESSAGE, str(job_id), MessageResult))


def runner_of(request: Request) -> JobRunner:
    """Find the jobs of the application that serves a request.

    Args:
        request: The request.

    Returns:
        The application's runner.
    """
    runner: JobRunner = request.app.state.runner
    return runner


def _common(job: TypedJob[Any]) -> dict[str, Any]:
    """Give what every job answer holds, saying why it failed as any error answer does.

    Args:
        job: The job.

    Returns:
        The fields shared by every job answer.
    """
    failure = (
        None if job.failure is None else job_problem(job.failure.error_type, job.failure.detail)
    )
    return {
        "job_id": job.job_id,
        "status": job.status,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "failure": failure,
    }


def _week_proposal(job: TypedJob[WeekProposal]) -> WeekProposalJobAnswer:
    """Answer a week proposal job.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    return WeekProposalJobAnswer(**_common(job), result=job.result)


def _fetch(job: TypedJob[FetchedActivities]) -> FetchJobAnswer:
    """Answer a fetch job, without the server's folder.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    result = (
        None
        if job.result is None
        else FetchReply(
            since=job.result.since,
            until=job.result.until,
            activities=job.result.activities,
            issues=job.result.issues,
        )
    )
    return FetchJobAnswer(**_common(job), result=result)


def _message(job: TypedJob[MessageResult]) -> MessageJobAnswer:
    """Answer a message job, keeping the server's error messages in its log.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    result = (
        None
        if job.result is None
        else MessageReply(
            message=job.result.message,
            outcome=job.result.outcome,
            facts=job.result.facts,
            memory_updates=job.result.memory_updates,
            proposals=job.result.proposals,
            proposals_failed=job.result.proposals_failure is not None,
        )
    )
    return MessageJobAnswer(**_common(job), result=result)
