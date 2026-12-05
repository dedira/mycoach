"""Steps of the scenarios saving the Goals section of the profile.

The page's form is driven in the browser over the invented athlete of the profile
scenarios, on the real clock; the season scenario saves the section through the API, as
the form sends it, over the invented athlete of the replanning scenarios on its Wednesday.
"""

import datetime as dt
import json
import re
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_bdd import given, parsers, then, when

from mycoach.api.app import API_PREFIX
from mycoach.races import TargetRaces
from mycoach.season import PhaseKind
from tests.fixtures.planning_scenario import RACES
from tests.fixtures.replanning_scenario import MOVED_RACE_DAY, REPLAN_NOON, SAVED_GOALS
from tests.functional.product import WEEK_REPLANS, Product
from tests.functional.steps.profile import HEART_RATE, PROFILE_PAGE, RefusedSave, store_profile

BUILT_SCENARIOS = frozenset({"AC-1110", "AC-1111", "AC-1112", "AC-1129"})
"""Scenarios whose behaviour is fully built and verified here."""

GOALS_PATH = "/profile/goals"
"""Path of the Goals section, saved with PUT."""

SEASON_PATH = "/season"
"""Path of the season outline the header reads."""

FIRST_RACE_DAY = dt.date(2030, 4, 7)
"""Day of the invented A race before the athlete moves it."""

WEEKS_TO_MOVED_RACE = 12
"""Whole weeks from Wednesday 16 January 2030 to 14 April 2030 (88 days), worked out by hand."""

RECORDED_RACES = [
    {
        "name": "Invented winter trail",
        "sport": "trail_running",
        "date": "2030-01-20",
        "start": None,
        "distance_km": 18,
        "climb_m": 600,
        "priority": "C",
    },
    *(race.model_dump(mode="json") for race in TargetRaces.model_validate(RACES).races),
]
"""Invented races of the profile scenarios, soonest first: a C race, then the A race."""

RACES_FILE = "races.json"
"""The file the Goals section writes, in the test's folder."""

PAST_RACE_DAY = "2020-03-10"
"""A day before any day the scenario runs on, and on which no race is recorded."""

ADDED_RACE = "Invented test trail"
"""Name of the race the athlete adds."""

LISTED_IN_ORDER: list[str | re.Pattern[str]] = [
    "Invented winter trail, C race",
    re.compile(
        f"{ADDED_RACE}, B race: Trail running, Sunday,? 10 March( 2030)?, 25.0 km, "
        "800 m of climbing"
    ),
    "Invented spring trail, A race",
]
"""How the Goals section lists the races once the B race is added, by date; the added
race's year is written while the scenario runs in another year."""

DISTANCE_FIELD = "distance"
"""The field of a race the form refuses before sending it, when it is left empty."""

REFUSALS: dict[str, str | re.Pattern[str]] = {
    "date": "races.2.date: a race cannot be added or moved before today",
    DISTANCE_FIELD: re.compile("a distance above zero"),
}
"""What the form says when it refuses each field of the race added, the third one."""


def _goals(page: Page) -> Locator:
    """Find the Goals section of the page.

    Args:
        page: The athlete's browser tab.

    Returns:
        The section.
    """
    return page.get_by_role("region", name="Goals")


def _adds_race(page: Page, profile_view: str, day: str, distance_km: str, priority: str) -> None:
    """Open the Goals form, add a race after the recorded ones, and try to save.

    The click goes through even when Save is disabled, as an athlete's click would, and
    then sends nothing.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        day: Race day typed, `YYYY-MM-DD`.
        distance_km: Distance typed, empty for none.
        priority: Priority chosen.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name="Edit Goals").click()
    form = page.get_by_role("form", name="Goals")
    form.get_by_role("button", name="Add a race").click()
    race = form.get_by_role("group", name=f"Race {len(RECORDED_RACES) + 1}")
    race.get_by_label("Name").fill(ADDED_RACE)
    race.get_by_label("Date").fill(day)
    race.get_by_label("Distance (km)").fill(distance_km)
    race.get_by_label("Climb (m)").fill("800")
    race.get_by_label("Priority").select_option(priority)
    form.get_by_role("button", name="Save").click(force=True)


@given("the athlete's races are recorded for 20 January 2030 and 7 April 2030")
def races_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete with a C race and the A race.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE)
    races = {"schema_version": 1, "races": RECORDED_RACES}
    (tmp_path / RACES_FILE).write_text(json.dumps(races), encoding="utf-8")


@when("the athlete moves the A race from 7 April 2030 to 14 April 2030 and saves the Goals section")
def moves_race(product: Product) -> None:
    """Save the section as recorded for the replanning that follows it.

    No replanning was asked for before, so the one found after comes from the save.

    Args:
        product: The product's API.
    """
    before = product.get(SEASON_PATH)["next_race"]
    assert before["date"] == f"{FIRST_RACE_DAY:%Y-%m-%d}"
    asked = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert asked.status_code == HTTPStatus.NOT_FOUND, asked.text
    saved = product.client.put(f"{API_PREFIX}{GOALS_PATH}", json=SAVED_GOALS)
    assert saved.status_code == HTTPStatus.OK, saved.text


@when(
    "the athlete adds a B race of 25 km and 800 m of climbing on 10 March 2030 "
    "and saves the Goals section"
)
def adds_b_race(page: Page, profile_view: str) -> None:
    """Add the B race in the form and save.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    _adds_race(page, profile_view, "2030-03-10", "25", "B")
    expect(page.get_by_role("form", name="Goals")).to_have_count(0)


@when(parsers.parse("the athlete adds a race {flaw} and saves the Goals section"))
def adds_flawed_race(page: Page, profile_view: str, flaw: str) -> None:
    """Add a race dated on a fixed past day, or one without a distance, and try to save.

    The past day is fixed, so a run crossing midnight never dates the race today.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        flaw: What is wrong with it.
    """
    races: dict[str, tuple[str, str]] = {
        "dated in the past": (PAST_RACE_DAY, "25"),
        "with no distance": ("2030-03-10", ""),
    }
    day, distance_km = races[flaw]
    _adds_race(page, profile_view, day, distance_km, "B")


@when("the Goals section is saved with the A race listed twice")
def saves_a_race_twice(tmp_path: Path, product: Product, refused_save: RefusedSave) -> None:
    """Send the recorded races with the A race listed again at the end.

    The form never sends a race twice by itself, so the section is sent to the API, as
    any client could send it.

    Args:
        tmp_path: Temporary directory of the test.
        product: The product's API.
        refused_save: Holds the races file before the save and the answer.
    """
    races = [*RECORDED_RACES, RECORDED_RACES[-1]]
    refused_save.before = {RACES_FILE: (tmp_path / RACES_FILE).read_bytes()}
    refused_save.answer = product.client.put(f"{API_PREFIX}{GOALS_PATH}", json={"races": races})


@then("the save is refused naming the second listing, and the races file is left as it was")
def twice_refused(tmp_path: Path, refused_save: RefusedSave) -> None:
    """The API answers 422 naming the second listing; the races file holds what it held.

    Args:
        tmp_path: Temporary directory of the test.
        refused_save: Holds the races file before the save and the answer.
    """
    answer = refused_save.answer
    assert answer.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, answer.text
    assert f"races.{len(RECORDED_RACES)}: the same race is listed twice" in answer.json()["detail"]
    assert {RACES_FILE: (tmp_path / RACES_FILE).read_bytes()} == refused_save.before


@then("the header counts the weeks left before 14 April 2030")
def weeks_left(product: Product) -> None:
    """The season the header reads counts the weeks from Wednesday to the moved race.

    Args:
        product: The product's API.
    """
    season: dict[str, Any] = product.get(SEASON_PATH)
    assert season["today"] == f"{REPLAN_NOON.date():%Y-%m-%d}"
    assert season["next_race"]["date"] == f"{MOVED_RACE_DAY:%Y-%m-%d}"
    assert season["next_race"]["weeks_until"] == WEEKS_TO_MOVED_RACE


@then("the season's taper ends on 14 April 2030")
def taper_moved(product: Product) -> None:
    """The taper ends on the new race day, and no phase ends on the old one.

    Args:
        product: The product's API.
    """
    phases = product.get(SEASON_PATH)["phases"]
    tapers = [phase["end"] for phase in phases if phase["kind"] == PhaseKind.TAPER]
    assert tapers == [f"{MOVED_RACE_DAY:%Y-%m-%d}"]
    assert f"{FIRST_RACE_DAY:%Y-%m-%d}" not in [phase["end"] for phase in phases]


@then("the Goals section lists it with priority B, between the recorded races by date")
def lists_b_race(page: Page) -> None:
    """The races are listed by date, the B race between the C and the A ones.

    Args:
        page: The athlete's browser tab.
    """
    races = _goals(page).get_by_role("listitem")
    expect(races).to_have_count(len(LISTED_IN_ORDER))
    for index, start in enumerate(LISTED_IN_ORDER):
        expect(races.nth(index)).to_contain_text(start)


@then(parsers.parse("the Goals section is refused naming its {field}, and nothing is saved"))
def goals_refused(page: Page, profile_view: str, field: str) -> None:
    """The form says which field is wrong; the page read again lists the recorded races.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        field: The field named.
    """
    form = page.get_by_role("form", name="Goals")
    expect(form.get_by_text(REFUSALS[field])).to_be_visible()
    if field == DISTANCE_FIELD:
        expect(form.get_by_role("button", name="Save")).to_be_disabled()
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    expect(_goals(page).get_by_role("listitem")).to_have_count(len(RECORDED_RACES))
    expect(_goals(page).get_by_text(ADDED_RACE)).to_have_count(0)
