"""Tests of the built web app served by the API, from a folder holding its files."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mycoach.api.app import API_PREFIX, create_app
from mycoach.application.settings import WEB_DIR_ENV, web_directory
from mycoach.errors import ConfigurationError

ENTRY_PAGE = "<!doctype html><title>MyCoach</title>"
"""Content of the entry page of the test folder."""

SCRIPT = "console.log('app');"
"""Content of a script file of the test folder."""


@pytest.fixture
def built_app(tmp_path: Path) -> Path:
    """Write a built web app with an entry page and one script.

    Args:
        tmp_path: A folder for this test.

    Returns:
        The folder of the built app.
    """
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(ENTRY_PAGE, encoding="utf-8")
    (tmp_path / "assets" / "index.js").write_text(SCRIPT, encoding="utf-8")
    return tmp_path


def test_the_root_opens_the_entry_page(built_app: Path) -> None:
    """The app opens at the root of the server."""
    client = TestClient(create_app(built_app))

    response = client.get("/")

    assert response.status_code == 200
    assert response.text == ENTRY_PAGE


def test_a_file_of_the_app_is_served_as_is(built_app: Path) -> None:
    """The app's scripts come from the server itself."""
    client = TestClient(create_app(built_app))

    response = client.get("/assets/index.js")

    assert response.status_code == 200
    assert response.text == SCRIPT


def test_a_path_of_the_app_opens_the_entry_page(built_app: Path) -> None:
    """A screen's path, opened or reloaded directly, gets the app, which shows the screen."""
    client = TestClient(create_app(built_app))

    response = client.get("/week/next")

    assert response.status_code == 200
    assert response.text == ENTRY_PAGE


def test_the_api_routes_still_answer_beside_the_app(built_app: Path) -> None:
    """Serving the app at the root hides no route of the API."""
    client = TestClient(create_app(built_app))

    assert client.get(f"{API_PREFIX}/health").json() == {"status": "ok"}
    assert client.get(f"{API_PREFIX}/docs").status_code == 200


def test_an_unknown_api_path_is_not_found_never_the_app(built_app: Path) -> None:
    """A client calling a route that does not exist is told so, not given a page."""
    client = TestClient(create_app(built_app))

    response = client.get(f"{API_PREFIX}/no-such-route")

    assert response.status_code == 404
    assert ENTRY_PAGE not in response.text


def test_the_entry_page_is_checked_again_on_each_visit(built_app: Path) -> None:
    """A rebuilt app is never run from a cached page naming files the build replaced."""
    client = TestClient(create_app(built_app))

    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/week").headers["cache-control"] == "no-cache"


def test_a_missing_file_of_the_app_is_not_found(built_app: Path) -> None:
    """A file a rebuild removed is not found, never answered with the entry page."""
    client = TestClient(create_app(built_app))

    response = client.get("/assets/index-old.js")

    assert response.status_code == 404


@pytest.mark.parametrize("path", ["/api", "/API/v1/no-such-route", f"{API_PREFIX}/no-such-route"])
def test_no_path_under_the_api_root_gets_the_app(built_app: Path, path: str) -> None:
    """A client with a wrong path under the API is told so, whatever its case."""
    client = TestClient(create_app(built_app))

    response = client.get(path)

    assert response.status_code == 404
    assert ENTRY_PAGE not in response.text


def test_the_api_answers_wrong_methods_and_slashes_as_without_the_app(built_app: Path) -> None:
    """The app changes nothing to how the API routes, redirects and refuses requests."""
    with_app = TestClient(create_app(built_app), follow_redirects=False)
    without_app = TestClient(create_app(), follow_redirects=False)
    requests = [
        ("GET", f"{API_PREFIX}/health/"),
        ("POST", f"{API_PREFIX}/health"),
        ("GET", f"{API_PREFIX}/memory/proposals/x/accept"),
        ("POST", f"{API_PREFIX}/no-such-route"),
    ]

    for method, path in requests:
        expected = without_app.request(method, path)
        answer = with_app.request(method, path)
        assert (answer.status_code, answer.headers.get("allow")) == (
            expected.status_code,
            expected.headers.get("allow"),
        )


@pytest.mark.parametrize("path", ["/", "/index.html", "/week"])
def test_a_write_to_the_app_is_refused(built_app: Path, path: str) -> None:
    """A client posting to the wrong address is told it cannot, never that it worked."""
    client = TestClient(create_app(built_app))

    response = client.post(path)

    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD"


@pytest.mark.parametrize("path", ["/favicon.ico", "/assets", "/assets/", "/ASSETS/old.js"])
def test_a_missing_file_is_never_answered_with_the_app(built_app: Path, path: str) -> None:
    """A browser asking for an icon or a build file the app lacks gets no page instead."""
    client = TestClient(create_app(built_app))

    assert client.get(path).status_code == 404


def test_the_app_is_unavailable_while_its_folder_is_gone(built_app: Path) -> None:
    """A rebuild that removes the whole folder makes the app unavailable, not the server fail."""
    client = TestClient(create_app(built_app))
    (built_app / "index.html").unlink()
    (built_app / "assets" / "index.js").unlink()
    (built_app / "assets").rmdir()
    built_app.rmdir()

    assert client.get("/week").status_code == 503


def test_a_screen_path_with_a_dot_opens_the_app(built_app: Path) -> None:
    """A screen whose path holds a dot, such as a week number, can be reloaded."""
    client = TestClient(create_app(built_app))

    assert client.get("/weeks/2026.48").text == ENTRY_PAGE


def test_an_unchanged_entry_page_is_not_sent_again(built_app: Path) -> None:
    """The check on each visit costs no download when the app has not changed."""
    client = TestClient(create_app(built_app))
    etag = client.get("/").headers["etag"]

    response = client.get("/week", headers={"If-None-Match": etag})

    assert response.status_code == 304


def test_the_app_is_unavailable_while_it_is_rebuilt(built_app: Path) -> None:
    """A screen asked while the build replaces the files says so, without a crash."""
    client = TestClient(create_app(built_app))
    (built_app / "index.html").unlink()

    assert client.get("/week").status_code == 503


def test_a_path_outside_the_folder_is_never_served(built_app: Path) -> None:
    """A path climbing out of the app's folder gets the app, never a file of the server."""
    (built_app.parent / "secret.txt").write_text("secret", encoding="utf-8")
    client = TestClient(create_app(built_app))

    response = client.get("/%2E%2E/secret.txt")

    assert "secret" not in response.text


def test_the_web_folder_must_hold_a_built_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A server started before the app is built says how to build it."""
    monkeypatch.setenv(WEB_DIR_ENV, str(tmp_path))

    with pytest.raises(ConfigurationError, match="mise run web:build"):
        web_directory()


def test_the_web_folder_is_read_from_the_environment(
    built_app: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The image names the folder it copies the built app to."""
    monkeypatch.setenv(WEB_DIR_ENV, str(built_app))

    assert web_directory() == built_app
