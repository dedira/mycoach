"""Tests of the days a fetch reads when the athlete gives some, or none."""

from datetime import date

import pytest
import time_machine

from mycoach.application.fetching import DEFAULT_WINDOW_DAYS, FetchWindow, fetch_window
from mycoach.errors import FetchWindowError

TODAY = date(2026, 3, 15)
"""Day the tests run on."""


@time_machine.travel(TODAY, tick=False)
def test_no_day_given_fetches_the_default_window_up_to_today() -> None:
    """Without days, the window ends today and spans the default number of days."""
    window = fetch_window(None, None)

    assert window == FetchWindow(since=date(2026, 2, 15), until=TODAY)
    assert (window.until - window.since).days == DEFAULT_WINDOW_DAYS


@time_machine.travel(TODAY, tick=False)
def test_a_first_day_alone_after_today_is_refused() -> None:
    """A first day in the future, with no last day, is an error, never an empty fetch."""
    with pytest.raises(FetchWindowError):
        fetch_window(date(2026, 3, 20), None)


def test_a_last_day_alone_ends_the_default_window() -> None:
    """A last day without a first one keeps the default length."""
    assert fetch_window(None, date(2026, 1, 31)).since == date(2026, 1, 3)


@time_machine.travel(TODAY, tick=False)
def test_a_first_day_alone_runs_until_today() -> None:
    """A first day without a last one reads up to today, such as a whole season."""
    assert fetch_window(date(2025, 9, 1), None) == FetchWindow(since=date(2025, 9, 1), until=TODAY)


def test_a_first_day_after_the_last_is_refused() -> None:
    """Days in the wrong order are an error, never an empty fetch."""
    with pytest.raises(FetchWindowError, match="comes after"):
        fetch_window(date(2026, 3, 10), date(2026, 3, 1))
