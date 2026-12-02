"""Steps of the season line of the daily view, driven in a headless browser on the built app.

The invented athlete is the one of the replanning scenarios, on the Wednesday of the week
the model proposed, with one A race eight weeks later, three days later or that day.
"""

import datetime as dt
import re
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.application.settings import DEFAULT_WEB_DIR, WEB_DIR_ENV
from mycoach.races import TargetRaces
from mycoach.season import SeasonPhases
from tests.fixtures.planning_scenario import RACES, prepare
from tests.fixtures.replanning_scenario import REPLAN_NOON
from tests.functional.daily_view import served_daily_view

BUILT_SCENARIOS = frozenset({"AC-321", "AC-322", "AC-323"})
"""Scenarios fully built and verified here."""

RULES_DIR = Path(__file__).parents[3] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

WEEKS_AHEAD = 8
"""Whole weeks from today to the race: inside its specific build."""

TODAY = REPLAN_NOON.date()
"""The Wednesday the athlete opens the app on."""

RACE_DAY = TODAY + dt.timedelta(weeks=WEEKS_AHEAD)
"""Day of the invented A race."""

INVENTED_RACES = TargetRaces.model_validate(RACES)
"""The invented races, read as the product reads them."""

RACE_NAME = INVENTED_RACES.races[0].name
"""Name of the invented A race."""


DAYS_AHEAD = 3
"""Days from today to the race in its last week."""


def _race_on(
    race_day: dt.date,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
) -> None:
    """Write the invented athlete with the race moved to a day, and go to the Wednesday.

    Args:
        race_day: The race's new day.
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    race = INVENTED_RACES.races[0].model_copy(update={"date": race_day})
    races = INVENTED_RACES.model_copy(update={"races": [race]})
    (tmp_path / "races.json").write_text(races.model_dump_json(), encoding="utf-8")
    freeze_day(TODAY)


@given("an A race is 8 weeks away")
def race_eight_weeks_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> None:
    """Move the invented race eight weeks after the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    _race_on(RACE_DAY, tmp_path, monkeypatch, freeze_day)


@given("an A race is today")
def race_today(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> None:
    """Move the invented race to the Wednesday itself.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    _race_on(TODAY, tmp_path, monkeypatch, freeze_day)


@given("an A race is 3 days away")
def race_three_days_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> None:
    """Move the invented race three days after the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    _race_on(TODAY + dt.timedelta(days=DAYS_AHEAD), tmp_path, monkeypatch, freeze_day)


@pytest.fixture
def season_view(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve the daily view over the invented athlete.

    Args:
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The address of the daily view.
    """
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        yield address


@when("the athlete opens the daily view")
def opens_daily_view(page: Page, season_view: str) -> None:
    """Open the daily view in the athlete's browser.

    Args:
        page: The athlete's browser tab.
        season_view: Address of the daily view.
    """
    page.goto(season_view)


@then("the header says 8 weeks before the race, in its specific build until the taper starts")
def header_says_season(page: Page) -> None:
    """The header names the weeks left, the race, the phase and the build's last day.

    Args:
        page: The athlete's browser tab.
    """
    phases = SeasonPhases.load(RULES_DIR)
    taper_start = RACE_DAY - dt.timedelta(weeks=phases.taper_weeks) + dt.timedelta(days=1)
    build_end = taper_start - dt.timedelta(days=1)
    header = page.get_by_role("main")
    expect(header.get_by_text(f"{WEEKS_AHEAD} weeks before {RACE_NAME}")).to_be_visible()
    until = f"{build_end:%a} {build_end.day} {build_end:%b}"
    expect(header.get_by_text(f"Specific build until {until}")).to_be_visible()


@then("the header says it is race day, naming the race, without a week count")
def header_says_race_day(page: Page) -> None:
    """The header says race day with the race's name, and no weeks or phase of any kind.

    Args:
        page: The athlete's browser tab.
    """
    main = page.get_by_role("main")
    expect(main.get_by_text(f"Race day: {RACE_NAME}")).to_be_visible()
    expect(main.get_by_text(f"before {RACE_NAME}")).to_have_count(0)
    expect(main.get_by_text(re.compile(r" until "))).to_have_count(0)


@then("the header says 3 days before the race")
def header_says_days(page: Page) -> None:
    """The header counts the days left, not the weeks.

    Args:
        page: The athlete's browser tab.
    """
    main = page.get_by_role("main")
    expect(main.get_by_text(f"{DAYS_AHEAD} days before {RACE_NAME}")).to_be_visible()
