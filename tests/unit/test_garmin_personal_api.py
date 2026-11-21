"""Unit tests for the Garmin Personal API adapter, with a mock HTTP transport."""

from datetime import date

import httpx
import pytest

from mycoach.errors import ActivitySourceAuthError, ActivitySourceRateLimitError
from mycoach.sources.garmin_personal_api import (
    ACTIVITY_SEARCH_PATH,
    PAGE_SIZE,
    TOKEN_PATH,
    GarminPersonalApiSource,
)

API_KEY = "test-key"
"""Fake personal key used by every test."""

BEARER_TOKEN = "test-token"  # noqa: S105
"""Fake bearer token returned by the mock token endpoint."""


def _source(handler: httpx.MockTransport) -> GarminPersonalApiSource:
    """Build a source wired to a mock transport.

    Args:
        handler: Mock transport answering the requests.

    Returns:
        The source.
    """
    return GarminPersonalApiSource(API_KEY, base_url="https://api.test", transport=handler)


def _token_or(page_for: dict[int, list[dict[str, int]]]) -> httpx.MockTransport:
    """Mock the token endpoint and an activity search answering by page offset.

    Args:
        page_for: Activity search result for each `start` offset.

    Returns:
        The mock transport.
    """

    def handle(request: httpx.Request) -> httpx.Response:
        """Answer one request.

        Args:
            request: The request sent by the adapter.

        Returns:
            The mocked response.
        """
        if request.url.path == TOKEN_PATH:
            assert request.headers["Authorization"] == f"ApiKey {API_KEY}"
            return httpx.Response(200, text=BEARER_TOKEN)
        assert request.url.path == ACTIVITY_SEARCH_PATH
        assert request.headers["Authorization"] == f"Bearer {BEARER_TOKEN}"
        return httpx.Response(200, json=page_for[int(request.url.params["start"])])

    return httpx.MockTransport(handle)


def test_activity_search_follows_pages_until_a_short_page() -> None:
    """Every page is read and concatenated in order."""
    first_page = [{"activityId": index} for index in range(PAGE_SIZE)]
    last_page = [{"activityId": PAGE_SIZE}]
    transport = _token_or({0: first_page, PAGE_SIZE: last_page})

    with _source(transport) as source:
        source.connect()
        activities = source.fetch_raw_activities(date(2026, 10, 1), date(2026, 10, 31))

    assert activities == first_page + last_page


@pytest.mark.parametrize(
    ("status", "expected_error"),
    [
        (401, ActivitySourceAuthError),
        (403, ActivitySourceAuthError),
        (429, ActivitySourceRateLimitError),
    ],
)
def test_token_exchange_failure_is_a_domain_error(
    status: int, expected_error: type[Exception]
) -> None:
    """A rejected or throttled key exchange raises the matching domain error."""
    transport = httpx.MockTransport(lambda _: httpx.Response(status))

    with _source(transport) as source, pytest.raises(expected_error):
        source.connect()
