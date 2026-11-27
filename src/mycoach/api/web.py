"""The built web app, served by the API from the same origin as its routes.

Every path outside the API opens the app's entry page unless it names one of its files,
so the app's own paths can be opened or reloaded directly. A path under the API prefix
that no route serves stays a not found answer, never the app's page.
"""

from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from mycoach.application.settings import WEB_ENTRY_PAGE

API_ROOT = "api/"
"""Start of every API path, relative to the root; it never opens the app's page."""

NOT_FOUND = 404
"""Status of an answer for a file the folder does not hold."""


class _WebAppFiles(StaticFiles):
    """Static files that answer an unknown path outside the API with the entry page."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Answer with the file at the path, or with the entry page for an app path.

        Args:
            path: The requested path, relative to the folder.
            scope: The request.

        Returns:
            The file, or the entry page.

        Raises:
            HTTPException: The path is under the API, or names no file and the method
                is not a read.
        """
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            is_app_path = error.status_code == NOT_FOUND and not path.startswith(API_ROOT)
            if not is_app_path:
                raise
            return await super().get_response(WEB_ENTRY_PAGE, scope)


def add_web_app(app: FastAPI, directory: Path) -> None:
    """Serve the built web app at the root, after every API route.

    Args:
        app: The application, its API routes already added.
        directory: The folder of the built app, holding its entry page.
    """
    app.mount("/", _WebAppFiles(directory=directory), name="web-app")
