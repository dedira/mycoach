"""The built web app, served by the API from the same origin as its routes.

A request under the API root never reaches the app: it is routed, answered and
redirected by the API exactly as without the app. Any other path names a file of the
app, or, without a file extension, a screen of the app, answered with its entry page so
a screen can be opened or reloaded directly. A missing file stays not found.
"""

from http import HTTPStatus
from pathlib import Path, PurePosixPath

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, PlainTextResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from mycoach.application.settings import WEB_ENTRY_PAGE

ENTRY_PAGE_HEADERS = {"Cache-Control": "no-cache"}
"""The entry page is checked again on each visit, so a rebuilt app never runs with a
cached page naming files the build replaced."""


class _WebAppFiles(StaticFiles):
    """The app's files, and its entry page for a screen's path."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Answer with the file at the path, or with the entry page for a screen's path.

        Args:
            path: The requested path, relative to the folder.
            scope: The request.

        Returns:
            The file, the entry page, or the error when the path names a file the app
            does not have or the method is not a read.
        """
        is_entry = path in {".", WEB_ENTRY_PAGE}
        if not is_entry:
            try:
                return await super().get_response(path, scope)
            except HTTPException as error:
                is_screen = (
                    error.status_code == HTTPStatus.NOT_FOUND and not PurePosixPath(path).suffix
                )
                if not is_screen:
                    return PlainTextResponse(
                        str(error.detail), status_code=error.status_code, headers=error.headers
                    )
        return self._entry_page()

    def _entry_page(self) -> Response:
        """Give the app's entry page, never cached without a check.

        Returns:
            The entry page.
        """
        directory = Path(str(self.directory))
        return FileResponse(directory / WEB_ENTRY_PAGE, headers=ENTRY_PAGE_HEADERS)


class _WebAppMiddleware:
    """Send every request outside the API root to the app's files, before routing."""

    def __init__(self, app: ASGIApp, files: ASGIApp, api_root: str) -> None:
        """Wrap the API.

        Args:
            app: The API.
            files: The app's files.
            api_root: Path under which every request goes to the API.
        """
        self._app = app
        self._files = files
        self._api_root = api_root.casefold()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Hand the request to the API or to the app's files.

        Args:
            scope: The request.
            receive: Reads the request.
            send: Sends the answer.
        """
        path = str(scope.get("path", "")).casefold()
        is_api = path == self._api_root or path.startswith(f"{self._api_root}/")
        is_app = scope["type"] == "http" and not is_api
        target = self._files if is_app else self._app
        await target(scope, receive, send)


def add_web_app(app: FastAPI, directory: Path, api_root: str) -> None:
    """Serve the built web app at every path outside the API root.

    Args:
        app: The application.
        directory: The folder of the built app, holding its entry page.
        api_root: Path under which every request stays with the API, such as `/api`.
    """
    app.add_middleware(
        _WebAppMiddleware, files=_WebAppFiles(directory=directory), api_root=api_root
    )
