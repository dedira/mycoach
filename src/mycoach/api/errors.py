"""The one place where a domain error becomes an HTTP status and an error body."""

from enum import StrEnum
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from mycoach.errors import (
    ActivitySourceAuthError,
    ActivitySourceError,
    ActivitySourceRateLimitError,
    ConfigurationError,
    ConstraintsChangedError,
    FactReferenceError,
    JournalChangedError,
    LanguageModelAnswerError,
    LanguageModelAuthError,
    LanguageModelBudgetError,
    LanguageModelError,
    LanguageModelRateLimitError,
    LanguageModelUnavailableError,
    MemoryConflictError,
    MemoryReferenceError,
    MyCoachError,
    PersonalDataLeakError,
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
    CONFIGURATION = "configuration"
    INTERNAL = "internal"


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
    MemoryReferenceError: _Answer(status=HTTPStatus.NOT_FOUND, kind=ErrorKind.NOT_FOUND),
    JournalChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    ConstraintsChangedError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    MemoryConflictError: _Answer(status=HTTPStatus.CONFLICT, kind=ErrorKind.CONFLICT),
    WriteLockTimeoutError: _Answer(status=HTTPStatus.SERVICE_UNAVAILABLE, kind=ErrorKind.BUSY),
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
    ActivitySourceAuthError: _Answer(
        status=HTTPStatus.INTERNAL_SERVER_ERROR, kind=ErrorKind.CONFIGURATION
    ),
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


def answer_for(error: MyCoachError) -> _Answer:
    """Find how an error is answered, from its own class up to `MyCoachError`.

    Args:
        error: The domain error.

    Returns:
        Its status and kind.
    """
    return next(ANSWERS[kind] for kind in type(error).__mro__ if kind in ANSWERS)


def problem_response(error: MyCoachError) -> JSONResponse:
    """Turn a domain error into its HTTP answer.

    Args:
        error: The domain error.

    Returns:
        The answer, with its status and a `Problem` body.
    """
    answer = answer_for(error)
    body = Problem(kind=answer.kind, detail=str(error))
    return JSONResponse(status_code=answer.status, content=body.model_dump(mode="json"))


async def _handle(_request: Request, error: Exception) -> JSONResponse:
    """Answer a domain error raised by a route.

    Args:
        _request: The request, unused.
        error: The error; only domain errors are routed here.

    Returns:
        The answer.

    Raises:
        Exception: The error itself, if it is not a domain error.
    """
    if not isinstance(error, MyCoachError):
        raise error
    return problem_response(error)


def handle_domain_errors(app: FastAPI) -> None:
    """Make every route answer a domain error with its status and a `Problem` body.

    Args:
        app: The application.
    """
    app.add_exception_handler(MyCoachError, _handle)
