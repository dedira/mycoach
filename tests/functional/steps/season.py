"""Steps of the season line of the daily view, driven in a headless browser on the built app.

The invented athlete is the one of the replanning scenarios, on the Wednesday of the week
the model proposed, with one A race eight weeks later.
"""

import datetime as dt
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

BUILT_SCENARIOS = frozenset({"AC-321"})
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


@given("an A race is 8 weeks away")
def race_eight_weeks_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> None:
    """Write the invented athlete with the race moved eight weeks after the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    race = INVENTED_RACES.races[0].model_copy(update={"date": RACE_DAY})
    races = INVENTED_RACES.model_copy(update={"races": [race]})
    (tmp_path / "races.json").write_text(races.model_dump_json(), encoding="utf-8")
    freeze_day(TODAY)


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
