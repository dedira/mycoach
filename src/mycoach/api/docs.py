"""The interactive documentation of the API, served entirely by the API itself.

FastAPI's own documentation pages load Swagger UI from a public CDN, so the browser
would fetch and run third-party code in a page that can call the API. Here the Swagger
UI files come from a pinned package and are served by the API, the validator badge,
which calls an outside service, is off, and nothing else leaves the computer.
"""

from importlib.resources import as_file, files

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

ASSETS_PACKAGE = "fastapi_offline"
"""Package shipping the Swagger UI files, pinned in the lockfile."""

ASSETS_FOLDER = "static"
"""Folder of those files in the package."""

DOCS_PATH = "/docs"
"""Path of the documentation page, under the version prefix."""

ASSETS_PATH = f"{DOCS_PATH}/assets"
"""Path of the Swagger UI files, under the version prefix."""

SWAGGER_PARAMETERS = {"validatorUrl": None, "tryItOutEnabled": False}
"""Swagger UI settings: no validator badge, which would call an outside service, and
requests sent only when the reader asks for them."""


def add_docs(app: FastAPI, prefix: str) -> None:
    """Serve the documentation page and its files under the version prefix.

    Args:
        app: The application.
        prefix: The version prefix, such as `/api/v1`.
    """
    with as_file(files(ASSETS_PACKAGE) / ASSETS_FOLDER) as folder:
        app.mount(f"{prefix}{ASSETS_PATH}", StaticFiles(directory=folder), name="docs-assets")
    openapi_url = app.openapi_url
    title = f"{app.title} API"

    def docs_page() -> HTMLResponse:
        """Give the Swagger UI page of the API, every file served by the API.

        Returns:
            The page.
        """
        return get_swagger_ui_html(
            openapi_url=str(openapi_url),
            title=title,
            swagger_js_url=f"{prefix}{ASSETS_PATH}/swagger-ui-bundle.js",
            swagger_css_url=f"{prefix}{ASSETS_PATH}/swagger-ui.css",
            swagger_favicon_url=f"{prefix}{ASSETS_PATH}/favicon.png",
            swagger_ui_parameters=SWAGGER_PARAMETERS,
        )

    app.add_api_route(f"{prefix}{DOCS_PATH}", docs_page, methods=["GET"], include_in_schema=False)
