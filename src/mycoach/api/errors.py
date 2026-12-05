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
    NO_VALUES,
    ActivityNotFoundError,
    ActivitySourceAuthError,
    ActivitySourceError,
    ActivitySourceRateLimitError,
    BriefSessionNotFoundError,
    ConfigurationError,
    ConstraintsChangedError,
    DebriefActivityError,
    ErrorValues,
    FactReferenceError,
    FetchAfterTodayError,
    FetchWindowError,
    FetchWindowReversedError,
    FetchWindowTooLongError,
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
    PastRaceError,
    PersonalDataLeakError,
    PlanRestoredError,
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


class ProblemCode(StrEnum):
    """What exactly went wrong, one code per error the athlete may meet.

    A client words each code in its own language, with the values the problem gives.
    """

    ACTIVITY_UNKNOWN = "activity_unknown"
    BRIEF_SESSION_UNKNOWN = "brief_session_unknown"
    BUSY = "busy"
    CONFIGURATION = "configuration"
    CONSTRAINTS_CHANGED = "constraints_changed"
    DEBRIEF_ACTIVITY_UNKNOWN = "debrief_activity_unknown"
    FACT_REFERENCE_UNKNOWN = "fact_reference_unknown"
    FETCH_AFTER_TODAY = "fetch_after_today"
    FETCH_WINDOW_INVALID = "fetch_window_invalid"
    FETCH_WINDOW_REVERSED = "fetch_window_reversed"
    FETCH_WINDOW_TOO_LONG = "fetch_window_too_long"
    FUTURE_DAY = "future_day"
    INTERNAL = "internal"
    JOB_IDENTIFIER_TAKEN = "job_identifier_taken"
    JOB_INTERRUPTED = "job_interrupted"
    JOB_PENDING = "job_pending"
    JOB_UNKNOWN = "job_unknown"
    JOURNAL_CHANGED = "journal_changed"
    MEMORY_CONFLICT = "memory_conflict"
    MEMORY_REFERENCE_UNKNOWN = "memory_reference_unknown"
    MESSAGE_PROCESSED = "message_processed"
    MODEL_ANSWER_INVALID = "model_answer_invalid"
    MODEL_BUDGET_SPENT = "model_budget_spent"
    MODEL_FAILED = "model_failed"
    MODEL_KEY_REFUSED = "model_key_refused"
    MODEL_RATE_LIMITED = "model_rate_limited"
    MODEL_UNAVAILABLE = "model_unavailable"
    NO_EARLIER_VERSION = "no_earlier_version"
    PAST_RACE = "past_race"
    PLAN_RESTORED = "plan_restored"
    PROFILE_FILE_UNREADABLE = "profile_file_unreadable"
    PROPOSAL_DECIDED = "proposal_decided"
    REMOVAL_UNKNOWN = "removal_unknown"
    REPORTED_SESSION_UNKNOWN = "reported_session_unknown"
    REQUEST_INVALID = "request_invalid"
    SOURCE_FAILED = "source_failed"
    SOURCE_KEY_REFUSED = "source_key_refused"
    SOURCE_RATE_LIMITED = "source_rate_limited"
    TAP_REUSED = "tap_reused"
    VERSION_CHANGED = "version_changed"
    VERSION_UNKNOWN = "version_unknown"
    WEEK_OVER = "week_over"
    WEEK_STARTED = "week_started"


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
        kind: What went wrong, so a client knows what the athlete can do about it.
        code: What exactly went wrong, for a client to word in its own language.
        detail: The error, in English, for a developer and the log.
        values: What the error names, typed, for the client's words.
    """

    model_config = ConfigDict(frozen=True)

    kind: ErrorKind
    code: ProblemCode
    detail: str
    values: ErrorValues = NO_VALUES


class _Answer(BaseModel):
    """How one domain error is answered.

    Attributes:
        status: The HTTP status.
        kind: The kind given in the body.
        code: The code given in the body.
    """

    model_config = ConfigDict(frozen=True)

    status: HTTPStatus
    kind: ErrorKind
    code: ProblemCode


ANSWERS: dict[type[MyCoachError], _Answer] = {
    FactReferenceError: _Answer(
        status=HTTPStatus.NOT_FOUND,
        kind=ErrorKind.NOT_FOUND,
        code=ProblemCode.FACT_REFERENCE_UNKNOWN,
    ),
    DebriefActivityError: _Answer(
        status=HTTPStatus.NOT_FOUND,
        kind=ErrorKind.NOT_FOUND,
        code=ProblemCode.DEBRIEF_ACTIVITY_UNKNOWN,
    ),
    TapReusedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.TAP_REUSED
    ),
    JobNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND, code=ProblemCode.JOB_UNKNOWN
    ),
    JobIdentifierTakenError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.JOB_IDENTIFIER_TAKEN
    ),
    JobInterruptedError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        kind=ErrorKind.UNAVAILABLE,
        code=ProblemCode.JOB_INTERRUPTED,
    ),
    MemoryReferenceError: _Answer(
        status=HTTPStatus.NOT_FOUND,
        kind=ErrorKind.NOT_FOUND,
        code=ProblemCode.MEMORY_REFERENCE_UNKNOWN,
    ),
    JournalChangedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.JOURNAL_CHANGED
    ),
    ConstraintsChangedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.CONSTRAINTS_CHANGED
    ),
    MemoryConflictError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.MEMORY_CONFLICT
    ),
    MessageProcessedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.MESSAGE_PROCESSED
    ),
    ProposalDecidedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.PROPOSAL_DECIDED
    ),
    WeekStartedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.WEEK_STARTED
    ),
    WeekOverError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.WEEK_OVER
    ),
    BriefSessionNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND,
        kind=ErrorKind.NOT_FOUND,
        code=ProblemCode.BRIEF_SESSION_UNKNOWN,
    ),
    ReportedSessionNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND,
        kind=ErrorKind.NOT_FOUND,
        code=ProblemCode.REPORTED_SESSION_UNKNOWN,
    ),
    RemovalNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND, code=ProblemCode.REMOVAL_UNKNOWN
    ),
    ProfileFileUnreadableError: _Answer(
        status=HTTPStatus.CONFLICT,
        kind=ErrorKind.CONFLICT,
        code=ProblemCode.PROFILE_FILE_UNREADABLE,
    ),
    FutureDayError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY, kind=ErrorKind.INVALID, code=ProblemCode.FUTURE_DAY
    ),
    PastRaceError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY, kind=ErrorKind.INVALID, code=ProblemCode.PAST_RACE
    ),
    ActivityNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND, code=ProblemCode.ACTIVITY_UNKNOWN
    ),
    NoEarlierVersionError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.NO_EARLIER_VERSION
    ),
    PlanRestoredError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.PLAN_RESTORED
    ),
    VersionChangedError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.VERSION_CHANGED
    ),
    VersionNotFoundError: _Answer(
        status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND, code=ProblemCode.VERSION_UNKNOWN
    ),
    WriteLockTimeoutError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.BUSY, code=ProblemCode.BUSY
    ),
    FetchAfterTodayError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        kind=ErrorKind.INVALID,
        code=ProblemCode.FETCH_AFTER_TODAY,
    ),
    FetchWindowReversedError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        kind=ErrorKind.INVALID,
        code=ProblemCode.FETCH_WINDOW_REVERSED,
    ),
    FetchWindowTooLongError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        kind=ErrorKind.INVALID,
        code=ProblemCode.FETCH_WINDOW_TOO_LONG,
    ),
    FetchWindowError: _Answer(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        kind=ErrorKind.INVALID,
        code=ProblemCode.FETCH_WINDOW_INVALID,
    ),
    JobPendingError: _Answer(
        status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT, code=ProblemCode.JOB_PENDING
    ),
    LanguageModelBudgetError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        kind=ErrorKind.BUDGET_SPENT,
        code=ProblemCode.MODEL_BUDGET_SPENT,
    ),
    LanguageModelRateLimitError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        kind=ErrorKind.UNAVAILABLE,
        code=ProblemCode.MODEL_RATE_LIMITED,
    ),
    LanguageModelUnavailableError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        kind=ErrorKind.UNAVAILABLE,
        code=ProblemCode.MODEL_UNAVAILABLE,
    ),
    ActivitySourceRateLimitError: _Answer(
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        kind=ErrorKind.UNAVAILABLE,
        code=ProblemCode.SOURCE_RATE_LIMITED,
    ),
    LanguageModelAnswerError: _Answer(
        status=HTTPStatus.BAD_GATEWAY,
        kind=ErrorKind.UPSTREAM,
        code=ProblemCode.MODEL_ANSWER_INVALID,
    ),
    LanguageModelAuthError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        kind=ErrorKind.CONFIGURATION,
        code=ProblemCode.MODEL_KEY_REFUSED,
    ),
    ActivitySourceAuthError: _Answer(
        status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM, code=ProblemCode.SOURCE_KEY_REFUSED
    ),
    LanguageModelError: _Answer(
        status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM, code=ProblemCode.MODEL_FAILED
    ),
    ActivitySourceError: _Answer(
        status=HTTPStatus.BAD_GATEWAY, kind=ErrorKind.UPSTREAM, code=ProblemCode.SOURCE_FAILED
    ),
    ConfigurationError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        kind=ErrorKind.CONFIGURATION,
        code=ProblemCode.CONFIGURATION,
    ),
    PersonalDataLeakError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.INTERNAL, code=ProblemCode.INTERNAL
    ),
    MyCoachError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.INTERNAL, code=ProblemCode.INTERNAL
    ),
}
"""How each domain error is answered. Every class of `mycoach.errors` has its own entry,
so a new error is answered on purpose."""


ANSWERS_BY_NAME = {kind.__name__: answer for kind, answer in ANSWERS.items()}
"""How each domain error is answered, by its class name, as a job records it."""


def job_problem(error_type: str, detail: str, values: ErrorValues) -> Problem:
    """Describe why a job failed, as any error answer would.

    Args:
        error_type: The name of the domain error the job recorded, or another name for
            a bug.
        detail: The error, in words; kept on the server when it may name its files.
        values: What the error names, typed.

    Returns:
        The problem, its detail hidden for a configuration problem or a bug.
    """
    answer = ANSWERS_BY_NAME.get(error_type, ANSWERS[MyCoachError])
    if answer.kind in HIDDEN_KINDS:
        return Problem(kind=answer.kind, code=answer.code, detail=HIDDEN_DETAIL[answer.kind])
    return Problem(kind=answer.kind, code=answer.code, detail=detail, values=values)


def answer_for(error: MyCoachError) -> _Answer:
    """Find how an error is answered, from its own class up to `MyCoachError`.

    Args:
        error: The domain error.

    Returns:
        Its status, kind and code.
    """
    return next(ANSWERS[kind] for kind in type(error).__mro__ if kind in ANSWERS)


def problem_response(answer: _Answer, error: Exception) -> JSONResponse:
    """Build an error answer, keeping a message that may name the server's files in its log.

    Args:
        answer: How the error is answered.
        error: The error.

    Returns:
        The answer, with a `Problem` body.
    """
    if answer.kind in HIDDEN_KINDS:
        LOGGER.error("Answered %s with %s", answer.kind, answer.status, exc_info=error)
        hidden = Problem(kind=answer.kind, code=answer.code, detail=HIDDEN_DETAIL[answer.kind])
        return _problem(answer.status, hidden)
    values = error.values if isinstance(error, MyCoachError) else NO_VALUES
    problem = Problem(kind=answer.kind, code=answer.code, detail=str(error), values=values)
    return _problem(answer.status, problem)


def _problem(status: HTTPStatus, problem: Problem) -> JSONResponse:
    """Build an error answer.

    Args:
        status: The HTTP status.
        problem: Its body.

    Returns:
        The answer, with a `Problem` body.
    """
    return JSONResponse(status_code=status, content=problem.model_dump(mode="json"))


async def _domain_error(_request: Request, error: Exception) -> JSONResponse:
    """Answer a domain error raised by a route, with the status of its class.

    Args:
        _request: The request, unused.
        error: The error, a `MyCoachError`.

    Returns:
        The answer.
    """
    answer = answer_for(error) if isinstance(error, MyCoachError) else ANSWERS[MyCoachError]
    return problem_response(answer, error)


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
    problem = Problem(kind=ErrorKind.INVALID, code=ProblemCode.REQUEST_INVALID, detail=detail)
    return _problem(HTTPStatus.UNPROCESSABLE_ENTITY, problem)


async def _unexpected_error(_request: Request, error: Exception) -> JSONResponse:
    """Answer an error that is not a domain error, a bug, without its message.

    Args:
        _request: The request, unused.
        error: The error.

    Returns:
        The answer.
    """
    return problem_response(ANSWERS[MyCoachError], error)


def handle_errors(app: FastAPI) -> None:
    """Make every error, expected or not, answer with its status and a `Problem` body.

    Args:
        app: The application.
    """
    app.add_exception_handler(MyCoachError, _domain_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(Exception, _unexpected_error)
