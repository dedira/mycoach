"""The API application: its version prefix, its routes and its OpenAPI document."""

from enum import StrEnum
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict

from mycoach.api.brief_writes import brief_routes
from mycoach.api.docs import add_docs
from mycoach.api.errors import handle_errors
from mycoach.api.jobs import JOB_ROUTES, job_routes
from mycoach.api.profile_writes import profile_write_routes
from mycoach.api.reads import read_routes
from mycoach.api.water_polo_writes import water_polo_routes
from mycoach.api.web import add_web_app
from mycoach.api.week_jobs import WEEK_JOB_ROUTES
from mycoach.api.writes import write_routes
from mycoach.application.jobs import JobRunner

API_VERSION = 1
"""Major version of the contract. A breaking change needs the next one, in a new prefix."""

API_ROOT = "/api"
"""Path under which every version of the API lives; the web app never answers there."""

API_PREFIX = f"{API_ROOT}/v{API_VERSION}"
"""Path prefix of every route of this version."""

TITLE = "MyCoach"
"""Name of the API in its OpenAPI document."""


class Status(StrEnum):
    """State of the server."""

    OK = "ok"


class Health(BaseModel):
    """Answer of the health route.

    Attributes:
        status: The server's state.
    """

    model_config = ConfigDict(frozen=True)

    status: Status


def create_app(web_app: Path | None = None) -> FastAPI:
    """Build the application with every route of the current version.

    Args:
        web_app: Folder of the built web app to serve at the root, or `None` for the API
            alone.

    Returns:
        The application.
    """
    app = FastAPI(
        title=TITLE,
        version=str(API_VERSION),
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None,
        redoc_url=None,
        generate_unique_id_function=operation_id,
    )
    app.state.runner = JobRunner()
    router = APIRouter(prefix=API_PREFIX)
    router.add_api_route("/health", health, methods=["GET"], response_model=Health)
    router.include_router(read_routes())
    router.include_router(write_routes())
    router.include_router(brief_routes())
    router.include_router(water_polo_routes())
    router.include_router(profile_write_routes())
    router.include_router(job_routes((*WEEK_JOB_ROUTES, *JOB_ROUTES)))
    app.include_router(router)
    add_docs(app, API_PREFIX)
    if web_app is not None:
        add_web_app(app, web_app, API_ROOT)
    handle_errors(app)
    return app


def operation_id(route: APIRoute) -> str:
    """Name an operation of the OpenAPI document after its route, for generated clients.

    Args:
        route: The route.

    Returns:
        The route's name, the name of the function that serves it.
    """
    return route.name


def health() -> Health:
    """Say that the server answers.

    Returns:
        The server's state.
    """
    return Health(status=Status.OK)
