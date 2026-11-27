"""The daily view as the athlete opens it: the API serving the built web app, read by a browser.

The server runs in the test's own process, so the services the scenario replaces at
their real address, such as the activity source, are replaced for the API too. The
browser is the one of the `page` fixture, headless.
"""

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import uvicorn

from mycoach.api.app import create_app
from mycoach.application.settings import web_directory

HOST = "127.0.0.1"
"""Interface the server listens on, never reachable from outside the computer."""

ANY_FREE_PORT = 0
"""Port the system picks among the free ones, so scenarios never collide."""

STARTUP_TIMEOUT_S = 10.0
"""Longest wait for the server to listen before the scenario fails."""

STARTUP_POLL_S = 0.05
"""Wait between two checks that the server listens."""

SHUTDOWN_TIMEOUT_S = 10.0
"""Longest wait for the server to stop once the scenario ended."""


@contextmanager
def served_daily_view() -> Iterator[str]:
    """Serve the API and the built web app for the length of a scenario.

    Yields:
        The address of the daily view.

    Raises:
        AssertionError: The server did not listen, or did not stop, in time.
    """
    config = uvicorn.Config(
        create_app(web_directory()), host=HOST, port=ANY_FREE_PORT, log_level="warning"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + STARTUP_TIMEOUT_S
    try:
        while not server.started:
            if time.monotonic() > deadline or not thread.is_alive():
                raise AssertionError("the API serving the daily view did not start")
            time.sleep(STARTUP_POLL_S)
        port = server.servers[0].sockets[0].getsockname()[1]
        yield f"http://{HOST}:{port}/"
    finally:
        server.should_exit = True
        thread.join(SHUTDOWN_TIMEOUT_S)
        assert not thread.is_alive(), "the API serving the daily view did not stop"
