"""Routes of the brief of the day: a session of today done, with its effort, or skipped.

Each is quick, without a model, and safe to send twice under one tap identifier. When
what it records departs from the plan, the week is planned again as a job (ADR 0022).
"""

from functools import partial
from http import HTTPStatus

from fastapi import APIRouter, Request

from mycoach.api.jobs import runner_of
from mycoach.api.writes import BUSY, FAILED, problems
from mycoach.application.auto_replan import Watched, replan_after
from mycoach.application.brief_actions import (
    BriefAnswer,
    BriefTap,
    DoneTap,
    mark_done,
    mark_skipped,
)
from mycoach.application.jobs import start_follow_up_replan

BRIEF_ERRORS = problems(
    (HTTPStatus.NOT_FOUND, "No session of today has this place in the version named"),
    (
        HTTPStatus.CONFLICT,
        "The week was planned again since the brief was read, or the tap recorded another fact",
    ),
    (HTTPStatus.UNPROCESSABLE_ENTITY, "The body holds no tap identifier, version, place or effort"),
    BUSY,
    FAILED,
)
"""Error answers of a tap on the brief."""


def brief_routes() -> APIRouter:
    """Build the routes of the brief.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter()
    router.add_api_route(
        "/today/sessions/done",
        mark_session_done,
        methods=["POST"],
        response_model=BriefAnswer,
        responses=BRIEF_ERRORS,
    )
    router.add_api_route(
        "/today/sessions/skip",
        skip_session,
        methods=["POST"],
        response_model=BriefAnswer,
        responses=BRIEF_ERRORS,
    )
    return router


def mark_session_done(tap: DoneTap, request: Request) -> BriefAnswer:
    """Record a session of today as done, with the effort the athlete gave.

    Args:
        tap: The tap.
        request: The request, for the application's jobs.

    Returns:
        The reported session, or the one the same tap recorded before.
    """
    return replan_after(
        partial(mark_done, tap),
        partial(start_follow_up_replan, runner_of(request)),
        Watched.DEPARTURES,
    )


def skip_session(tap: BriefTap, request: Request) -> BriefAnswer:
    """Record a session of today as skipped; the week is planned again for it.

    Args:
        tap: The tap.
        request: The request, for the application's jobs.

    Returns:
        The skipped session, or the one the same tap recorded before.
    """
    return replan_after(
        partial(mark_skipped, tap),
        partial(start_follow_up_replan, runner_of(request)),
        Watched.DEPARTURES,
    )
