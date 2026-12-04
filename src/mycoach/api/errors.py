"""The one place where an error becomes an HTTP status and a `Problem` body.

Every error answer has the same shape, whatever went wrong, so a client parses one
record. An error whose message names the server's own files or settings is logged on the
server and answered with a fixed sentence, so nothing of the server's files leaves it.
"""

import logging
from enum import StrEnum
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from mycoach.errors import (
    ActivityNotFoundError,
    ActivitySourceAuthError,
    ActivitySourceError,
    ActivitySourceRateLimitError,
    BriefSessionNotFoundError,
    ConfigurationError,
    ConstraintsChangedError,
    DebriefActivityError,
    FactReferenceError,
    FetchWindowError,
    FutureDayError,
    JobIdentifierTakenError,
    JobInterruptedError,
    JobNotFoundError,
    JobPendingError,
    JournalChangedError,
    LanguageModelAnswerError,
    LanguageModelAuthError,
    LanguageModelBudgetError,
    LanguageModelError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
    MemoryConflictError,
    MemoryReferenceError,
    MessageProcessedError,
    MyCoachError,
    NoEarlierVersionError,
    PersonalDataLeakError,
    PlanRestoredError,
    ProfileChangedError,
    ProfileFileUnreadableError,
    ProposalDecidedError,
    RemovalNotFoundError,
    ReportedSessionNotFoundError,
    TapReusedError,
    VersionChangedError,
    VersionNotFoundError,
    WeekOverError,
    WeekStartedError,
    WriteLockTimeoutError,
)


class ErrorKind(StrEnum):
    """What went wrong, so a client knows what the athlete can do about it."""

    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    BUSY = "busy"
    UNAVAILABLE = "unavailable"
    BUDGET_SPENT = "budget_spent"
    UPSTREAM = "upstream"
    INVALID = "invalid"
    CONFIGURATION = "configuration"
    INTERNAL = "internal"


HIDDEN_KINDS = frozenset({ErrorKind.CONFIGURATION, ErrorKind.INTERNAL})
"""Kinds whose message stays in the server's log: it may name files or settings."""

HIDDEN_DETAIL = {
    ErrorKind.CONFIGURATION: "The server cannot read its files or settings: see its log.",
    ErrorKind.INTERNAL: "The server failed: see its log.",
}
"""What the client is told for a kind whose message stays on the server."""

LOGGER = logging.getLogger(__name__)
"""Logs the errors whose message the client does not get."""


class Problem(BaseModel):
    """Body of every error answer.

    Attributes:
        kind: What went wrong.
        detail: The error, in words, for the athlete.
    """

    model_config = ConfigDict(frozen=True)

    kind: ErrorKind
    detail: str


class _Answer(BaseModel):
    """How one domain error is answered.

    Attributes:
        status: The HTTP status.
        kind: The kind given in the body.
    """

    model_config = ConfigDict(frozen=True)

    status: HTTPStatus
    kind: ErrorKind


ANSWERS: dict[type[MyCoachError], _Answer] = {
    FactReferenceError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    DebriefActivityError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    TapReusedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    JobNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    JobIdentifierTakenError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    JobInterruptedError: _Answer(status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.UNAVAILABLE),
    MemoryReferenceError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    JournalChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    ConstraintsChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    MemoryConflictError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    MessageProcessedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    ProposalDecidedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    WeekStartedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    WeekOverError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    BriefSessionNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    ReportedSessionNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    RemovalNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    ProfileFileUnreadableError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    ProfileChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    FutureDayError: _Answer(status=HTTPStatus.UNPROCESSABLE_ENTITY, kind=ErrorKind.INVALID),
    ActivityNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    NoEarlierVersionError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    PlanRestoredError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    VersionChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    VersionNotFoundError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    WriteLockTimeoutError: _Answer(status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.BUSY),
    FetchWindowError: _Answer(status=HTTPStatus.UNPROCESSABLE_ENTITY, kind=ErrorKind.INVALID),
    JobPendingError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    LanguageModelBudgetError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.BUDGET_SPENT
    ),
    LanguageModelRateLimitError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.UNAVAILABLE
    ),
    LanguageModelUnavailableError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.UNAVAILABLE
    ),
    ActivitySourceRateLimitError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.UNAVAILABLE
    ),
    LanguageModelAnswerError: _Answer(status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM),
    LanguageModelAuthError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.CONFIGURATION
    ),
    ActivitySourceAuthError: _Answer(status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM),
    LanguageModelError: _Answer(status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM),
    ActivitySourceError: _Answer(status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM),
    ConfigurationError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.CONFIGURATION
    ),
    PersonalDataLeakError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.INTERNAL
    ),
    MyCoachError: _Answer(status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.INTERNAL),
}
"""How each domain error is answered. Every class of `mycoach.errors` has its own entry,
so a new error is answered on purpose."""


ANSWERS_BY_NAME = {kind.__name__: answer for kind, answer in ANSWERS.items()}
"""How each domain error is answered, by its class name, as a job records it."""


def job_problem(error_type: str, detail: str) -> Problem:
    """Describe why a job failed, as any error answer would.

    Args:
        error_type: The name of the domain error the job recorded, or another name for
            a bug.
        detail: The error, in words; kept on the server when it may name its files.

    Returns:
        The problem, its detail hidden for a configuration problem or a bug.
    """
    answer = ANSWERS_BY_NAME.get(error_type, ANSWERS[MyCoachError])
    shown = HIDDEN_DETAIL[answer.kind] if answer.kind in HIDDEN_KINDS else detail
    return Problem(kind=answer.kind, detail=shown)


def answer_for(error: MyCoachError) -> _Answer:
    """Find how an error is answered, from its own class up to `MyCoachError`.

    Args:
        error: The domain error.

    Returns:
        Its status and kind.
    """
    return next(ANSWERS[kind] for kind in type(error).__mro__ if kind in ANSWERS)


def problem_response(status: HTTPStatus, kind: ErrorKind, error: Exception) -> JSONResponse:
    """Build an error answer, keeping a message that may name the server's files in its log.

    Args:
        status: The HTTP status.
        kind: What went wrong.
        error: The error.

    Returns:
        The answer, with a `Problem` body.
    """
    if kind in HIDDEN_KINDS:
        LOGGER.error("Answered %s with %s", kind, status, exc_info=error)
        return _problem(status, kind, HIDDEN_DETAIL[kind])
    return _problem(status, kind, str(error))


def _problem(status: HTTPStatus, kind: ErrorKind, detail: str) -> JSONResponse:
    """Build an error answer.

    Args:
        status: The HTTP status.
        kind: What went wrong.
        detail: The error, in words, for the athlete.

    Returns:
        The answer, with a `Problem` body.
    """
    body = Problem(kind=kind, detail=detail)
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


async def _domain_error(_request: Request, error: Exception) -> JSONResponse:
    """Answer a domain error raised by a route, with the status of its class.

    Args:
        _request: The request, unused.
        error: The error, a `MyCoachError`.

    Returns:
        The answer.
    """
    answer = answer_for(error) if isinstance(error, MyCoachError) else ANSWERS[MyCoachError]
    return problem_response(answer.status, answer.kind, error)


async def _invalid_request(_request: Request, error: Exception) -> JSONResponse:
    """Answer a request whose path, query or body does not match the contract.

    Args:
        _request: The request, unused.
        error: The validation error, a `RequestValidationError`.

    Returns:
        The answer, naming each invalid part and why, without the server's code.
    """
    problems = error.errors() if isinstance(error, RequestValidationError) else []
    detail = "; ".join(
        f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
        for problem in problems
    )
    return _problem(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorKind.INVALID, detail)


async def _unexpected_error(_request: Request, error: Exception) -> JSONResponse:
    """Answer an error that is not a domain error, a bug, without its message.

    Args:
        _request: The request, unused.
        error: The error.

    Returns:
        The answer.
    """
    return problem_response(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorKind.INTERNAL, error)


def handle_errors(app: FastAPI) -> None:
    """Make every error, expected or not, answer with its status and a `Problem` body.

    Args:
        app: The application.
    """
    app.add_exception_handler(MyCoachError, _domain_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(Exception, _unexpected_error)
