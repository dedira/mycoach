"""Command `mycoach-api`: serve the API with Uvicorn, one process, one worker."""

import argparse
import sys

import uvicorn

from mycoach.api.app import create_app
from mycoach.application.settings import (
    API_HOST_ENV,
    API_PORT_ENV,
    DEFAULT_API_HOST,
    DEFAULT_API_PORT,
    WEB_DIR_ENV,
    api_host,
    api_port,
    web_directory,
)
from mycoach.errors import MyCoachError

EXIT_OK = 0
"""Process exit code once the server stopped normally."""

EXIT_ERROR = 1
"""Process exit code when the server cannot start."""


def main(argv: list[str] | None = None) -> int:
    """Serve the API until the process is stopped.

    Args:
        argv: Command line arguments, `sys.argv[1:]` when `None`.

    Returns:
        Process exit code.
    """
    argparse.ArgumentParser(
        prog="mycoach-api",
        description=(
            f"Serve the MyCoach API. Interface and port from {API_HOST_ENV} "
            f"(default {DEFAULT_API_HOST}) and {API_PORT_ENV} (default {DEFAULT_API_PORT}); "
            f"the built web app from {WEB_DIR_ENV}."
        ),
    ).parse_args(argv)
    try:
        host, port, web_app = api_host(), api_port(), web_directory()
    except MyCoachError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    uvicorn.run(create_app(web_app), host=host, port=port)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
