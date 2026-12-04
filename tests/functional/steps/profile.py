"""Steps of `acceptance/profile.feature`: what the coach reads about the athlete, by section.

The invented athlete is the one of the planning scenarios, with a heart rate file of its
own. The page is opened in a headless browser on the built app served by the API; the
scenarios about a missing value or a file that cannot be read read the profile through
the API.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.application.settings import DEFAULT_WEB_DIR, HEART_RATE_ENV, WEB_DIR_ENV
from mycoach.races import TargetRaces
from tests.fixtures.planning_scenario import RACES, REFERENCES, prepare
from tests.functional.daily_view import served_daily_view
from tests.functional.product import Product

BUILT_SCENARIOS = frozenset({"AC-1100", "AC-1101", "AC-1102"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

PROFILE = "/profile"
"""Address of the profile, by section."""

HEART_RATE = {"max_bpm": 190, "resting_bpm": 50, "coefficient_set": "male"}
"""Invented heart rate profile, without a lactate threshold."""

SECTIONS = [
    "Profile",
    "Morphology",
    "Performance",
    "Training zones",
    "Goals",
    "Constraints and availability",
    "Health",
    "Interaction preferences",
]
"""The sections of the profile page, in the order the scenario names them."""

RACE_NAME = TargetRaces.model_validate(RACES).races[0].name
"""Name of the invented race."""


def _store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, heart_rate: dict[str, Any]) -> None:
    """Write the invented athlete's files, with a heart rate file, and point the product at them.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        heart_rate: The heart rate file to write.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    heart_rate_file = tmp_path / "heart_rate.json"
    heart_rate_file.write_text(json.dumps(heart_rate), encoding="utf-8")
    monkeypatch.setenv(HEART_RATE_ENV, str(heart_rate_file))


@given("the athlete's profile, performance references, races and constraints are stored")
def profile_stored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete's files.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    _store(tmp_path, monkeypatch, HEART_RATE)


@given("the athlete gave no resting heart rate")
def no_resting_heart_rate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete with a heart rate file holding only the maximum.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    _store(tmp_path, monkeypatch, {"max_bpm": HEART_RATE["max_bpm"]})


@given("the races file is not valid")
def races_not_valid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete, then break its races file.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    _store(tmp_path, monkeypatch, HEART_RATE)
    (tmp_path / "races.json").write_text("{not json", encoding="utf-8")


@pytest.fixture
def profile_view(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve the built app over the invented athlete.

    Args:
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The address of the daily view.
    """
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        yield address


@pytest.fixture
def profile_read() -> dict[str, Any]:
    """Hold the profile the API answered.

    Returns:
        An empty record, filled when the athlete opens the page.
    """
    return {}


@when("the athlete taps Profile in the header")
def taps_profile(page: Page, profile_view: str) -> None:
    """Open the daily view, then follow the Profile link of the header.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(profile_view)
    page.get_by_role("navigation", name="Screens").get_by_role("link", name="Profile").click()


@when("the athlete opens the profile page")
def opens_profile(product: Product, profile_read: dict[str, Any]) -> None:
    """Read the profile as the page reads it.

    Args:
        product: The product's API.
        profile_read: Where the answer is kept.
    """
    profile_read.update(product.get(PROFILE))


@then(
    "the profile page shows the sections Profile, Morphology, Performance, Training zones, "
    "Goals, Constraints and availability, Health, and Interaction preferences, in that order"
)
def sections_in_order(page: Page) -> None:
    """Every section shows, in order.

    Args:
        page: The athlete's browser tab.
    """
    titles = page.get_by_role("main").get_by_role("region").locator("h2")
    expect(titles).to_have_text(SECTIONS)


@then("each section shows the values the coach reads")
def sections_show_values(page: Page) -> None:
    """The stored values show in their sections, and the sections without any say so.

    Args:
        page: The athlete's browser tab.
    """
    main = page.get_by_role("main")
    performance = main.get_by_role("region", name="Performance")
    expect(performance.get_by_text(f"{HEART_RATE['max_bpm']} bpm")).to_be_visible()
    expect(performance.get_by_text(f"{REFERENCES['vma_kmh']:.1f} km/h")).to_be_visible()
    expect(main.get_by_role("region", name="Goals").get_by_text(RACE_NAME)).to_be_visible()
    constraints = main.get_by_role("region", name="Constraints and availability")
    expect(constraints.get_by_role("heading", name="Availability", exact=True)).to_be_visible()
    nothing = re.compile("^Nothing the coach reads is recorded here yet\\.$")
    expect(main.get_by_role("region", name="Health").get_by_text(nothing)).to_be_visible()


@then("the Performance section says the resting heart rate is missing and what it is used for")
def resting_said_missing(profile_read: dict[str, Any]) -> None:
    """The resting heart rate is listed missing, with its use.

    Args:
        profile_read: The profile the API answered.
    """
    missing = {m["value"]: m["used_for"] for m in profile_read["performance"]["missing"]}
    assert missing["resting_heart_rate"]
    assert profile_read["performance"]["max_heart_rate_bpm"] == HEART_RATE["max_bpm"]


@then("no value is shown in its place")
def no_resting_value(profile_read: dict[str, Any]) -> None:
    """The resting heart rate has no value.

    Args:
        profile_read: The profile the API answered.
    """
    assert profile_read["performance"]["resting_heart_rate_bpm"] is None


@then("the Goals section says the races could not be read, naming the file")
def races_named(profile_read: dict[str, Any]) -> None:
    """The races file is named, and no race is listed.

    Args:
        profile_read: The profile the API answered.
    """
    assert profile_read["goals"]["unreadable_files"] == ["races.json"]
    assert profile_read["goals"]["races"] == []


@then("the other sections show their values")
def others_show(profile_read: dict[str, Any]) -> None:
    """Performance and constraints still show what is stored.

    Args:
        profile_read: The profile the API answered.
    """
    assert profile_read["performance"]["maximal_aerobic_speed_kmh"] == REFERENCES["vma_kmh"]
    assert profile_read["performance"]["unreadable_files"] == []
    assert profile_read["constraints"]["constraints"] is not None
