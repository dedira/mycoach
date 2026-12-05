"""Steps of `acceptance/activity-source.feature` run from the daily view of the web app.

The athlete's browser opens the daily view served by the API, and clicks its button.
Garmin is replaced at its real address by the recorded payloads, as for the API scenarios, and
the day is set so that the window of the last 28 days holds them all.
"""

import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import respx
import time_machine
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.application.settings import (
    CONSTRAINTS_ENV,
    DEFAULT_WEB_DIR,
    HEART_RATE_ENV,
    IDENTIFIERS_ENV,
    RACES_ENV,
    REFERENCES_ENV,
    WEB_DIR_ENV,
)
from mycoach.sources.garmin_personal_api import (
    ACTIVITY_SEARCH_PATH,
    SOURCE_NAME,
    TOKEN_PATH,
)
from mycoach.store import ACTIVITIES_DIR, QUARANTINE_DIR
from tests.functional.daily_view import served_daily_view
from tests.functional.steps.activity_source import BEARER_TOKEN, FetchRun

BUILT_SCENARIOS = frozenset({"AC-706", "AC-707", "AC-708", "AC-710"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

TODAY = datetime(2030, 1, 29, 12, tzinfo=UTC)
"""Day the scenarios run on: its last 28 days hold every recorded activity, whose dates
were shifted to January 2030. The server runs in UTC, so its local day is this one."""

SERVER_TIME_ZONE = "UTC"
"""Time zone of the server's process, so its local day never depends on the computer's."""

SOURCE_LABEL = "Garmin"
"""How the activity source is named in what the athlete reads."""

FETCH_BUTTON = "Fetch activities"
"""Name of the button of the daily view that fetches the activities."""

FETCHED_SENTENCE = (
    "Fetched 2 activities from Wednesday 2 January to Tuesday 29 January,"
    " 1 set aside for impossible measurements."
)
"""What the daily view says once the plausible run and the elevation spike are fetched."""

SINCE_LABEL = "Fetch since"
"""Label of the date the daily view fetches from."""

PICKED_SINCE = "2030-01-01"
"""First day the athlete picks, as the date field takes it."""

PICKED_SENTENCE = "from Tuesday 1 January to Tuesday 29 January"
"""The window the daily view names once the activities since the picked day came."""

PLAUSIBLE_RUN_DAY = "Wed 2 Jan"
"""How the activities table writes the day of the plausible run."""

UNKNOWN_EFFORT = "Unknown"
"""What the effort badge says of an activity whose effort the coach cannot estimate."""

REFUSED_KEY = "personal API key"
"""What the daily view names when the activity source refuses the key."""

FAILED_STEP = "activity search"
"""Step of the fetch that fails when Garmin errs while listing the activities."""

SERVER_ERROR = 500
"""Status Garmin answers when it fails on its side."""

PRIVATE_FILES_ENV = (CONSTRAINTS_ENV, HEART_RATE_ENV, IDENTIFIERS_ENV, RACES_ENV, REFERENCES_ENV)
"""Settings naming the athlete's private files, which the daily view reads besides the
fetch: each one is pointed at a missing file, so a scenario never reads the real ones."""

OUTCOME_TIMEOUT_MS = 15_000
"""Longest wait for the daily view to say how a fetch ended, polls included."""


EFFORT_CELL = 4
"""Place of the effort in a row of the activities table: after date, name, duration and
distance, before the trash button."""


@pytest.fixture
def daily_view(
    data_dir: Path, garmin: respx.MockRouter, monkeypatch: pytest.MonkeyPatch, page: Page
) -> Iterator[str]:
    """Serve the daily view on the scenario's day, over the simulated Garmin.

    The browser's clock is set to the same day, so the page writes the days of the
    scenario's year as days of its current year.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
        monkeypatch: Pytest helper to change the environment.
        page: The athlete's browser tab.

    Yields:
        The address of the daily view, served from the app `mise run test:functional`
        just built.
    """
    for name in PRIVATE_FILES_ENV:
        monkeypatch.setenv(name, str(data_dir / "absent" / name))
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    monkeypatch.setenv("TZ", SERVER_TIME_ZONE)
    time.tzset()
    page.clock.set_system_time(TODAY)
    try:
        with time_machine.travel(TODAY, tick=True), served_daily_view() as address:
            yield address
    finally:
        monkeypatch.undo()
        time.tzset()


@given("the activity source fails while listing the activities")
def search_fails(data_dir: Path, garmin: respx.MockRouter) -> None:
    """Garmin accepts the key, then fails on its side when asked for the activities.

    Args:
        data_dir: Data directory of the product.
        garmin: Router replacing Garmin.
    """
    garmin.post(TOKEN_PATH).respond(200, text=BEARER_TOKEN)
    garmin.get(ACTIVITY_SEARCH_PATH).respond(SERVER_ERROR)


@when("the athlete asks for the latest activities from the daily view")
def ask_from_daily_view(page: Page, daily_view: str) -> None:
    """Open the daily view and click its button.

    Args:
        page: The athlete's browser tab.
        daily_view: Address of the daily view.
    """
    page.goto(daily_view)
    page.get_by_role("button", name=FETCH_BUTTON).click()


@when("the athlete asks for the activities since 1 January 2030 from the daily view")
def ask_since_from_daily_view(page: Page, daily_view: str) -> None:
    """Open the daily view, pick the first day, and click the fetch button.

    Args:
        page: The athlete's browser tab.
        daily_view: Address of the daily view.
    """
    page.goto(daily_view)
    page.get_by_label(SINCE_LABEL).fill(PICKED_SINCE)
    page.get_by_role("button", name=FETCH_BUTTON).click()


@then("the daily view says the activities came from Tuesday 1 January to Tuesday 29 January")
def says_picked_window(page: Page) -> None:
    """The view names the window from the day picked to today.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_text(PICKED_SENTENCE)).to_be_visible(timeout=OUTCOME_TIMEOUT_MS)


@then(
    "the activities table lists the plausible run of Wednesday 2 January, its effort unknown"
    " without a heart rate profile"
)
def lists_plausible_run(page: Page) -> None:
    """The table, read again once the fetch ended, holds the run with an Unknown badge.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    row = table.get_by_role("row").filter(has_text=PLAUSIBLE_RUN_DAY)
    expect(row).to_have_count(1, timeout=OUTCOME_TIMEOUT_MS)
    expect(row.get_by_role("cell").nth(EFFORT_CELL)).to_have_text(UNKNOWN_EFFORT)


@then("the daily view says how many activities came, over which days, and how many were set aside")
def says_what_came(page: Page) -> None:
    """The view says the count, the window of the last 28 days and the activity set aside.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_text(FETCHED_SENTENCE)).to_be_visible(timeout=OUTCOME_TIMEOUT_MS)


@then("every activity fetched is stored locally")
def stored_locally(page: Page, fetch_run: FetchRun, data_dir: Path) -> None:
    """Each activity Garmin served is stored, among the activities or set apart.

    Args:
        page: The athlete's browser tab, which said the fetch ended.
        fetch_run: Run of the scenario, holding what Garmin served.
        data_dir: Data directory of the product.
    """
    store = data_dir / SOURCE_NAME
    for activity_id in fetch_run.served:
        name = f"{activity_id}.json"
        is_stored = (store / ACTIVITIES_DIR / name).is_file()
        is_set_apart = (store / QUARANTINE_DIR / name).is_file()
        assert is_stored or is_set_apart, f"activity {activity_id} was not stored"


@then("the daily view says the fetch failed, naming the activity source and the failed step")
def says_failure(page: Page) -> None:
    """An alert of the view names Garmin and the activity search.

    Args:
        page: The athlete's browser tab.
    """
    alert = page.get_by_role("alert").filter(has_text=SOURCE_LABEL)
    expect(alert).to_contain_text(FAILED_STEP, timeout=OUTCOME_TIMEOUT_MS)


@then("the daily view says the activity source refused the key and that a new one is needed")
def says_key_refused(page: Page) -> None:
    """An alert of the view names Garmin, the token exchange and the personal key.

    Args:
        page: The athlete's browser tab.
    """
    alert = page.get_by_role("alert").filter(has_text=SOURCE_LABEL)
    expect(alert).to_contain_text(REFUSED_KEY, timeout=OUTCOME_TIMEOUT_MS)
    expect(alert).to_contain_text("token exchange")


@then("the athlete can ask for the latest activities again")
def can_ask_again(page: Page) -> None:
    """The button can be clicked again once the fetch failed.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_role("button", name=FETCH_BUTTON)).to_be_enabled()
