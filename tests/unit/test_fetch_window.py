"""Tests of the days a fetch reads when the athlete gives some, or none."""

from datetime import date

import pytest
import time_machine

from mycoach.application.fetching import (
    DEFAULT_WINDOW_DAYS,
    LONGEST_WINDOW_DAYS,
    FetchWindow,
    fetch_window,
)
from mycoach.errors import ErrorValues, FetchWindowError, FetchWindowTooLongError

TODAY = date(2026, 3, 15)
"""Day the tests run on."""


@time_machine.travel(TODAY, tick=False)
def test_no_day_given_fetches_the_default_window_up_to_today() -> None:
    """Without days, the window ends today and spans the default days, both ends included."""
    window = fetch_window(None, None)

    assert window == FetchWindow(since=date(2026, 2, 16), until=TODAY)
    assert (window.until - window.since).days + 1 == DEFAULT_WINDOW_DAYS


@time_machine.travel(TODAY, tick=False)
def test_a_first_day_alone_after_today_is_refused() -> None:
    """A first day in the future, with no last day, is an error, never an empty fetch."""
    with pytest.raises(FetchWindowError):
        fetch_window(date(2026, 3, 20), None)


@time_machine.travel(TODAY, tick=False)
def test_a_last_day_alone_ends_the_default_window() -> None:
    """A last day without a first one keeps the default length."""
    assert fetch_window(None, date(2026, 1, 31)).since == date(2026, 1, 4)


@time_machine.travel(TODAY, tick=False)
def test_a_last_day_after_today_is_refused() -> None:
    """Days not lived yet hold no activity: asking for them is an error."""
    with pytest.raises(FetchWindowError, match="after today"):
        fetch_window(date(2026, 3, 1), date(2026, 3, 16))


@time_machine.travel(TODAY, tick=False)
def test_a_window_of_the_longest_length_is_read() -> None:
    """A window of exactly the longest length, both ends included, is accepted."""
    window = fetch_window(date(2025, 3, 15), TODAY)

    assert (window.until - window.since).days + 1 == LONGEST_WINDOW_DAYS


@time_machine.travel(TODAY, tick=False)
def test_a_window_longer_than_the_longest_is_refused() -> None:
    """A window one day too long is an error that says to fetch it in parts."""
    with pytest.raises(FetchWindowTooLongError, match="in parts") as refused:
        fetch_window(date(2025, 3, 14), TODAY)

    assert refused.value.values == ErrorValues(
        first=date(2025, 3, 14),
        last=TODAY,
        count=LONGEST_WINDOW_DAYS + 1,
        limit=LONGEST_WINDOW_DAYS,
    )


@time_machine.travel(TODAY, tick=False)
def test_a_first_day_alone_runs_until_today() -> None:
    """A first day without a last one reads up to today, such as a whole season."""
    assert fetch_window(date(2025, 9, 1), None) == FetchWindow(since=date(2025, 9, 1), until=TODAY)


@time_machine.travel(TODAY, tick=False)
def test_a_first_day_after_the_last_is_refused() -> None:
    """Days in the wrong order are an error, never an empty fetch."""
    with pytest.raises(FetchWindowError, match="comes after"):
        fetch_window(date(2026, 3, 10), date(2026, 3, 1))
