"""Steps of the language of the app, driven in a headless browser on the built app.

These scenarios open the app as the athlete's browser does, with no language chosen
beforehand. The invented athlete is the one of the replanning scenarios, on the
Wednesday of the week the model proposed; the browser's clock is set to that day too.
"""

from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.application.settings import DEFAULT_WEB_DIR, WEB_DIR_ENV
from tests.fixtures.planning_scenario import prepare
from tests.fixtures.replanning_scenario import REPLAN_NOON
from tests.functional.daily_view import served_daily_view

BUILT_SCENARIOS = frozenset({"AC-1200", "AC-1201"})
"""Scenarios fully built and verified here."""

TODAY = REPLAN_NOON.date()
"""The Wednesday the athlete opens the app on."""

FRENCH_WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
"""The French names of the weekdays, Monday first."""

FRENCH_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
"""The French names of the months, January first."""

LANGUAGE_LABEL = "Langue"
"""The name of the language choice in French, where the app opens."""

ENGLISH = "en"
"""The value of English in the language choice."""


def in_french(day: date) -> str:
    """Write a day in long and in French, without its year, as an athlete reads it.

    Args:
        day: The day.

    Returns:
        The day, such as "mercredi 2 décembre".
    """
    return f"{FRENCH_WEEKDAYS[day.weekday()]} {day.day} {FRENCH_MONTHS[day.month - 1]}"


@pytest.fixture
def language_view(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[date], None]
) -> Iterator[str]:
    """Serve the app over the invented athlete, on the Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.

    Yields:
        The address of the app.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    freeze_day(TODAY)
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        yield address


def open_app(page: Page, address: str) -> None:
    """Open the app in the athlete's browser, its clock on the Wednesday.

    Args:
        page: The athlete's browser tab.
        address: Address of the app.
    """
    page.clock.set_fixed_time(REPLAN_NOON)
    page.goto(address)


def expect_french(page: Page) -> None:
    """The page and the texts of its header, daily view and chat are in French.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.locator("html")).to_have_attribute("lang", "fr")
    expect(page.get_by_role("link", name="Aujourd'hui")).to_be_visible()
    expect(page.get_by_role("combobox", name=LANGUAGE_LABEL)).to_have_value("fr")
    expect(page.get_by_role("button", name="Récupérer les activités")).to_be_visible()
    expect(page.get_by_role("tab", name="Mémoire")).to_be_visible()
    expect(page.get_by_role("textbox", name="Message au coach")).to_be_visible()
    expect(page.get_by_role("button", name="Envoyer")).to_be_visible()


def expect_english(page: Page) -> None:
    """The page and the texts of its header and daily view are in English.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.locator("html")).to_have_attribute("lang", ENGLISH)
    expect(page.get_by_role("link", name="Today")).to_be_visible()
    expect(page.get_by_role("combobox", name="Language")).to_have_value(ENGLISH)
    expect(page.get_by_role("button", name="Fetch activities")).to_be_visible()
    expect(page.get_by_role("textbox", name="Message to the coach")).to_be_visible()


@given("the athlete never chose a language")
def never_chose(language_view: str) -> None:
    """The browser holds no language: the context of these scenarios sets none.

    Args:
        language_view: Address of the app.
    """


@when("the athlete opens the app for the first time")
def opens_app(page: Page, language_view: str) -> None:
    """Open the app.

    Args:
        page: The athlete's browser tab.
        language_view: Address of the app.
    """
    open_app(page, language_view)


@then("the texts of the daily view and the chat are in French")
def texts_in_french(page: Page) -> None:
    """The header, the daily view and the chat speak French.

    Args:
        page: The athlete's browser tab.
    """
    expect_french(page)


@then("dates are written in French")
def dates_in_french(page: Page) -> None:
    """Today's date is written in long, in French.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_role("main").get_by_text(in_french(TODAY))).to_be_visible()


@given("the app is in French")
def app_in_french(page: Page, language_view: str) -> None:
    """Open the app, which speaks French as nothing else was chosen.

    Args:
        page: The athlete's browser tab.
        language_view: Address of the app.
    """
    open_app(page, language_view)
    expect_french(page)


@when("the athlete chooses English")
def chooses_english(page: Page) -> None:
    """Choose English in the header.

    Args:
        page: The athlete's browser tab.
    """
    page.get_by_role("combobox", name=LANGUAGE_LABEL).select_option(ENGLISH)


@then("the texts of the app are in English")
def texts_in_english(page: Page) -> None:
    """The app speaks English at once.

    Args:
        page: The athlete's browser tab.
    """
    expect_english(page)


@then("the choice is kept when the app is opened again")
def choice_kept(page: Page, language_view: str) -> None:
    """Opened again, the app still speaks English.

    Args:
        page: The athlete's browser tab.
        language_view: Address of the app.
    """
    page.goto(language_view)
    expect_english(page)
