"""The built web app, served by the API from the same origin as its routes.

A request under the API root never reaches the app: it is routed, answered and
redirected by the API exactly as without the app. Any other read names a file of the
app or a screen of the app, a screen answered with the entry page so it can be opened
or reloaded directly. A missing file of the build stays not found, and the app is only
read, never written to.
"""

import stat
from collections.abc import Mapping
from http import HTTPStatus
from pathlib import Path, PurePosixPath

import anyio
from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import PlainTextResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from mycoach.application.settings import WEB_ENTRY_PAGE

ENTRY_PAGE_HEADERS = {"Cache-Control": "no-cache"}
"""The entry page is checked again on each visit, so a rebuilt app never runs with a
cached page naming files the build replaced."""

BUILD_FILES = "assets"
"""Folder where the build writes its own files, set as `build.assetsDir` in
`web/vite.config.ts`; a path there is never a screen."""

READ_METHODS = ("GET", "HEAD")
"""Methods the app's files answer; any other is refused."""

ALLOW_HEADER = {"Allow": ", ".join(READ_METHODS)}
"""Header telling a refused client which methods the app's files answer."""

ENTRY_PATHS = frozenset({".", WEB_ENTRY_PAGE})
"""Paths, relative to the folder, that name the entry page itself."""


class _WebAppFiles(StaticFiles):
    """The app's files, and its entry page for a screen's path."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Answer a read with the file at the path, or with the entry page for a screen.

        Args:
            path: The requested path, relative to the folder.
            scope: The request.

        Returns:
            The file or the entry page; a refusal for a method that is not a read; not
            found for a missing file of the build.
        """
        is_read = scope["method"] in READ_METHODS
        if not is_read:
            return _refusal(HTTPStatus.METHOD_NOT_ALLOWED, ALLOW_HEADER)
        if path in ENTRY_PATHS:
            return await self._entry_page(scope)
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            is_screen = error.status_code == HTTPStatus.NOT_FOUND and not _names_a_file(path)
            if not is_screen:
                return _refusal(HTTPStatus(error.status_code), error.headers)
        return await self._entry_page(scope)

    async def check_config(self) -> None:
        """Skip the check that the folder exists, made once at startup by the settings.

        While the app is rebuilt its folder may be gone: the entry page then answers
        unavailable instead of the request failing.
        """

    async def _entry_page(self, scope: Scope) -> Response:
        """Give the app's entry page, checked again on each visit.

        Args:
            scope: The request, whose conditional headers may answer "not modified".

        Returns:
            The entry page, or "not modified"; unavailable while the app is rebuilt.
        """
        full_path, stat_result = await anyio.to_thread.run_sync(self.lookup_path, WEB_ENTRY_PAGE)
        is_page = stat_result is not None and stat.S_ISREG(stat_result.st_mode)
        if stat_result is None or not is_page:
            return _refusal(HTTPStatus.SERVICE_UNAVAILABLE, None)
        response = self.file_response(full_path, stat_result, scope)
        response.headers.update(ENTRY_PAGE_HEADERS)
        return response


def _names_a_file(path: str) -> bool:
    """Tell whether a path names a file of the build rather than a screen.

    Args:
        path: The requested path, relative to the folder.

    Returns:
        Whether it is in the build's own folder, or the folder itself, or a file at the
        root such as the icon; a deeper path holding a dot, such as a week number, is
        a screen.
    """
    parts = PurePosixPath(path.casefold()).parts
    is_build_file = bool(parts) and parts[0] == BUILD_FILES
    is_root_file = len(parts) == 1 and bool(PurePosixPath(parts[0]).suffix)
    return is_build_file or is_root_file


def _refusal(status: HTTPStatus, headers: Mapping[str, str] | None) -> Response:
    """Answer a request the app's files cannot serve.

    Args:
        status: The HTTP status.
        headers: Headers to send, such as the allowed methods.

    Returns:
        The answer, its status phrase as body.
    """
    return PlainTextResponse(status.phrase, status_code=status, headers=headers)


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
        _WebAppMiddleware,
        files=_WebAppFiles(directory=directory, check_dir=False),
        api_root=api_root,
    )
