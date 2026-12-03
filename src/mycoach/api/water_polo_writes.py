"""Routes of the water-polo sessions of the activities table: added, corrected, removed.

Each is quick, without a model, and safe to send twice: a session or a correction under
one identifier is recorded once, a removal sent again removes nothing, and undoing a
removal again records nothing. None asks for a replanning: the coach reads the
new load at its next one.
"""

from http import HTTPStatus

from fastapi import APIRouter

from mycoach.api.writes import BUSY, FAILED, problems
from mycoach.application.water_polo import (
    AddedSession,
    RecordedReport,
    RemovedSession,
    RestoredSession,
    SessionCorrection,
    SessionRemoval,
    SessionRestore,
    add_session,
    correct_session,
    remove_session,
    restore_session,
)

NOT_LISTED = (HTTPStatus.NOT_FOUND, "No water-polo session is listed for this day and identifier")
"""Answer of a write naming a water-polo row that does not exist."""

REUSED = (
    HTTPStatus.CONFLICT,
    "The identifier already recorded another report, or its report was removed since",
)
"""Answer of a write whose identifier the client already used for something else."""

ADD_ERRORS = problems(
    REUSED,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "The body holds no identifier, day, kind, positive duration or effort, or the day is"
        " after today",
    ),
    BUSY,
    FAILED,
)
"""Error answers of adding a water-polo session."""

CORRECTION_ERRORS = problems(
    NOT_LISTED,
    REUSED,
    (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "The body holds no identifier, session, positive duration or effort",
    ),
    BUSY,
    FAILED,
)
"""Error answers of correcting a water-polo session."""

REMOVAL_ERRORS = problems(
    NOT_LISTED,
    (HTTPStatus.CONFLICT, "The identifier already removed another row"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body names no removal or no session"),
    BUSY,
    FAILED,
)
"""Error answers of removing a water-polo session."""

RESTORE_ERRORS = problems(
    (HTTPStatus.NOT_FOUND, "No removal of a water-polo row has that identifier"),
    (HTTPStatus.CONFLICT, "The session changed since its removal"),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body names no removal"),
    BUSY,
    FAILED,
)
"""Error answers of bringing a removed water-polo session back."""


def water_polo_routes() -> APIRouter:
    """Build the routes of the water-polo sessions.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    router.add_api_route(
        "/water-polo/sessions",
        add_water_polo_session,
        methods=["POST"],
        response_model=RecordedReport,
        responses=ADD_ERRORS,
    )
    router.add_api_route(
        "/water-polo/corrections",
        correct_water_polo_session,
        methods=["POST"],
        response_model=RecordedReport,
        responses=CORRECTION_ERRORS,
    )
    router.add_api_route(
        "/water-polo/removals",
        remove_water_polo_session,
        methods=["POST"],
        response_model=RemovedSession,
        responses=REMOVAL_ERRORS,
    )
    router.add_api_route(
        "/water-polo/restores",
        restore_water_polo_session,
        methods=["POST"],
        response_model=RestoredSession,
        responses=RESTORE_ERRORS,
    )
    return router


def add_water_polo_session(added: AddedSession) -> RecordedReport:
    """Record a water-polo practice or match the athlete adds, without a model.

    Args:
        added: The session.

    Returns:
        The report recorded, or the one the same session recorded before.
    """
    return add_session(added)


def correct_water_polo_session(correction: SessionCorrection) -> RecordedReport:
    """Record a new duration and effort for a listed water-polo session, without a model.

    Args:
        correction: The correction.

    Returns:
        The report recorded, or the one the same correction recorded before.
    """
    return correct_session(correction)


def remove_water_polo_session(removal: SessionRemoval) -> RemovedSession:
    """Remove a listed water-polo session with every report of it, until it is brought back.

    Args:
        removal: The removal and its row.

    Returns:
        The reports removed; sent again, it removes nothing and answers the same.
    """
    return remove_session(removal)


def restore_water_polo_session(restore: SessionRestore) -> RestoredSession:
    """Bring a removed water-polo session back, with the reports its removal took out.

    Args:
        restore: The removal, as its answer named it.

    Returns:
        The reports recorded again; sent twice, the second records nothing.
    """
    return restore_session(restore)
