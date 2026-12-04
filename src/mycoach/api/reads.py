"""Routes that read what the coach knows, one per screen of the web app; none writes."""

import datetime as dt
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Query

from mycoach.api.errors import Problem
from mycoach.application.facts import RecordedFacts, recorded_facts
from mycoach.application.history import ActivityPage, activity_page
from mycoach.application.load_history import WeeklyLoadHistory, weekly_load_history
from mycoach.application.memory import MemoryView, show_memory
from mycoach.application.plans import PlannedWeek, planned_week
from mycoach.application.profile import athlete_profile
from mycoach.application.season import current_season
from mycoach.application.today import DueToday, due_today
from mycoach.application.training import LoadReading, current_load
from mycoach.application.week_inputs import Week
from mycoach.athlete_profile import AthleteProfile
from mycoach.season import SeasonOutline

READ_ERRORS: dict[int | str, dict[str, Any]] = {
    HTTPStatus.INTERNAL_SERVER_ERROR.value: {
        "model": Problem,
        "description": "The server cannot read its files or settings, or failed",
    },
}
"""Error answers every read may give, for the OpenAPI document."""

INVALID_REQUEST: dict[int | str, dict[str, Any]] = {
    HTTPStatus.UNPROCESSABLE_ENTITY.value: {
        "model": Problem,
        "description": "The path or the query does not name a known value",
    },
}
"""Error answer of a read whose path takes a value, for the OpenAPI document."""


def read_routes() -> APIRouter:
    """Build the read routes.

    Returns:
        A router holding them, without the version prefix.
    """
    router = APIRouter(responses=READ_ERRORS)
    router.add_api_route("/today", read_today, methods=["GET"], response_model=DueToday)
    router.add_api_route("/load", read_load, methods=["GET"], response_model=LoadReading)
    router.add_api_route(
        "/load/weeks", read_weekly_load, methods=["GET"], response_model=WeeklyLoadHistory
    )
    router.add_api_route(
        "/activities",
        read_activities,
        methods=["GET"],
        response_model=ActivityPage,
        responses=INVALID_REQUEST,
    )
    router.add_api_route(
        "/weeks/{week}",
        read_week,
        methods=["GET"],
        response_model=PlannedWeek,
        responses=INVALID_REQUEST,
    )
    router.add_api_route("/season", read_season, methods=["GET"], response_model=SeasonOutline)
    router.add_api_route("/memory", read_memory, methods=["GET"], response_model=MemoryView)
    router.add_api_route("/facts", read_facts, methods=["GET"], response_model=RecordedFacts)
    router.add_api_route("/profile", read_profile, methods=["GET"], response_model=AthleteProfile)
    return router


def read_today() -> DueToday:
    """Give what is due today: the load and the activities waiting for an effort.

    Returns:
        What is due.
    """
    return due_today()


def read_load() -> LoadReading:
    """Give the training load up to today, and where a missing heart rate profile goes.

    Returns:
        The load.
    """
    return current_load()


def read_weekly_load() -> WeeklyLoadHistory:
    """Read the load of the recent calendar weeks, done and targeted by their plans.

    Returns:
        Twelve weeks before the current one and the current one, oldest first.
    """
    return weekly_load_history()


def read_activities(page: Annotated[int, Query(ge=1)] = 1) -> ActivityPage:
    """Give one page of the recorded activities, newest first, with their efforts.

    Args:
        page: Number of the page, the newest activities on page 1.

    Returns:
        The page; a page past the last one is empty.
    """
    return activity_page(page)


def read_week(week: Week) -> PlannedWeek:
    """Give the stored plan of a week and whether it passes the rules.

    Args:
        week: The current week or the next one.

    Returns:
        The week, without a plan when none is stored.
    """
    return planned_week(week)


def read_season() -> SeasonOutline:
    """Give where today sits in the season, between the athlete's A races.

    Returns:
        The phases from today on, the current one and the next A race.
    """
    return current_season()


def read_memory() -> MemoryView:
    """Give what the coach remembers and the proposals waiting for the athlete.

    Returns:
        The memory, as of today on the server's clock.
    """
    return show_memory(dt.datetime.now().astimezone().date())


def read_facts() -> RecordedFacts:
    """Give the facts recorded from the athlete's messages, with their references.

    Returns:
        The facts and the messages they come from.
    """
    return recorded_facts()


def read_profile() -> AthleteProfile:
    """Give what the coach reads about the athlete, by section.

    Returns:
        The sections, each naming a missing value or a file it cannot read.
    """
    return athlete_profile()
