"""Steps of `acceptance/profile.feature`: what the coach reads about the athlete, by section.

The invented athlete is the one of the planning scenarios, with a heart rate file of its
own and a weight in its training references. Every scenario opens the page in a
headless browser on the built app served by the API, and reads what it shows.
"""

import datetime as dt
import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, then, when

from mycoach.application.settings import (
    DEFAULT_WEB_DIR,
    HEART_RATE_ENV,
    REFERENCES_ENV,
    WEB_DIR_ENV,
)
from mycoach.profile_reading import VALUE_USES
from mycoach.profile_value import ProfileValue
from mycoach.races import TargetRaces
from tests.fixtures.planning_scenario import RACES, REFERENCES, prepare
from tests.functional.daily_view import served_daily_view

BUILT_SCENARIOS = frozenset(
    {"AC-1100", "AC-1101", "AC-1102", "AC-1105", "AC-1106", "AC-1120", "AC-1123", "AC-1122"}
)
"""Scenarios of the feature whose behaviour is fully built and verified here."""

PROFILE_PAGE = "profile"
"""Address of the profile page, relative to the app."""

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

PROFILE_REFERENCES = {**REFERENCES, "weight_kg": 68.5}
"""The invented training references, with a weight for the Morphology section."""

TEST_DAY = re.compile("tested .*1 December")
"""How the page writes the invented one date of all the tests, beside the aerobic speed,
which has no day of its own."""

RACES_UNREADABLE = "Could not read races.json: check the file."
"""What the Goals section says when the races file cannot be read."""

ZONE_REFERENCES = {**REFERENCES, "vma_kmh": 16.0, "ftp_w": 230}
"""Invented training references the zones scenario names: VMA 16 km/h, FTP 230 W."""

ZONE_ROWS = {
    "1 Recovery": ["50 to 140 bpm", "up to 9.0 km/h", "slower than 6:42 /km", "up to 127 W"],
    "4 Threshold": ["168 to 180 bpm", "12.6 to 14.9 km/h", "4:02 to 4:45 /km", "207 to 242 W"],
    "6 Anaerobic": ["above 16.8 km/h", "faster than 3:34 /km", "above 276 W"],
    "7 Sprint": ["none"] * 5,
}
"""Ranges the page shows for some zones of the invented references, worked out by hand."""

ZONE_NAMES = [
    "1 Recovery",
    "2 Endurance",
    "3 Tempo",
    "4 Threshold",
    "5 VO2max",
    "6 Anaerobic",
    "7 Sprint",
]
"""Every zone, by number and name, from the lightest."""

SPEED_NEEDS_VMA = "Speed and pace ranges need: Maximal aerobic speed (VMA)."
"""What the Training zones section says without a VMA."""

REFERENCES_FILE = "profile-references.json"
"""Name of the invented athlete's training references file."""

BROKEN_JSON = "{not json"
"""Content of a private file the coach cannot read."""

RACE_NAME = TargetRaces.model_validate(RACES).races[0].name
"""Name of the invented race."""


def store_profile(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    heart_rate: dict[str, Any],
    references: dict[str, Any] = PROFILE_REFERENCES,
) -> None:
    """Write the invented athlete's files, with its own heart rate and references.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        heart_rate: The heart rate file to write.
        references: The training references to write.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    references_file = tmp_path / REFERENCES_FILE
    references_file.write_text(json.dumps(references), encoding="utf-8")
    monkeypatch.setenv(REFERENCES_ENV, str(references_file))
    heart_rate_file = tmp_path / "heart_rate.json"
    heart_rate_file.write_text(json.dumps(heart_rate), encoding="utf-8")
    monkeypatch.setenv(HEART_RATE_ENV, str(heart_rate_file))


@dataclass
class RefusedSave:
    """A save sent to the API, with the files of the section before it.

    Attributes:
        before: Each file of the section, by name, as it was before the save.
        answer: The status and the body the API answered.
    """

    before: dict[str, bytes] = field(default_factory=dict)
    answer: Any = None


@pytest.fixture
def refused_save() -> RefusedSave:
    """Share one save between the steps of a scenario.

    Returns:
        An empty save.
    """
    return RefusedSave()


@given("the athlete's profile, performance references, races and constraints are stored")
def profile_stored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete's files.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE)


@given("the athlete gave no resting heart rate")
def no_resting_heart_rate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete with a heart rate file holding only the maximum.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, {"max_bpm": HEART_RATE["max_bpm"]})


@given(
    "the athlete's resting heart rate is 50 bpm, maximal heart rate 190 bpm, VMA 16 km/h "
    "and threshold power 230 watts"
)
def zone_references(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete with the references the scenario names.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE, ZONE_REFERENCES)


@given("the athlete gave no VMA")
def no_vma(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete's references without a maximal aerobic speed.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    without = {key: value for key, value in ZONE_REFERENCES.items() if key != "vma_kmh"}
    store_profile(tmp_path, monkeypatch, HEART_RATE, without)


@given("the races file is not valid")
def races_not_valid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete, then break its races file.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE)
    (tmp_path / "races.json").write_text(BROKEN_JSON, encoding="utf-8")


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
def opens_profile(page: Page, profile_view: str) -> None:
    """Open the profile page.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    expect(page.get_by_role("region", name="Performance")).to_be_visible()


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

    The invented athlete recorded no body area at risk and no interaction preference, so
    Health and Interaction preferences say they are missing.

    Args:
        page: The athlete's browser tab.
    """
    main = page.get_by_role("main")
    morphology = main.get_by_role("region", name="Morphology")
    expect(morphology.get_by_text(f"{PROFILE_REFERENCES['weight_kg']:.1f} kg")).to_be_visible()
    performance = main.get_by_role("region", name="Performance")
    expect(performance.get_by_text(TEST_DAY)).to_be_visible()
    expect(performance.get_by_text(f"{HEART_RATE['max_bpm']} bpm")).to_be_visible()
    expect(performance.get_by_text(f"{REFERENCES['vma_kmh']:.1f} km/h")).to_be_visible()
    expect(main.get_by_role("region", name="Goals").get_by_text(RACE_NAME)).to_be_visible()
    constraints = main.get_by_role("region", name="Constraints and availability")
    expect(constraints.get_by_role("heading", name="Availability", exact=True)).to_be_visible()
    health = main.get_by_role("region", name="Health")
    expect(health.get_by_text("Body areas at risk: missing.")).to_be_visible()
    preferences = main.get_by_role("region", name="Interaction preferences")
    expect(preferences.get_by_text("Answer length and reasons: missing.")).to_be_visible()


@then("the Performance section says the resting heart rate is missing and what it is used for")
def resting_said_missing(page: Page) -> None:
    """The resting heart rate is listed missing, with its use.

    Args:
        page: The athlete's browser tab.
    """
    performance = page.get_by_role("region", name="Performance")
    expect(performance.get_by_text("Resting heart rate: missing.")).to_be_visible()
    use = VALUE_USES[ProfileValue.RESTING_HEART_RATE]
    expect(performance.get_by_text(use, exact=True).first).to_be_visible()


@then("no value is shown in its place")
def no_resting_value(page: Page) -> None:
    """No resting heart rate is shown.

    Args:
        page: The athlete's browser tab.
    """
    performance = page.get_by_role("region", name="Performance")
    expect(performance.get_by_text("Resting heart rate", exact=True)).to_have_count(0)


@then("the Goals section says the races could not be read, naming the file")
def races_named(page: Page) -> None:
    """The races file is named, and no race is listed.

    Args:
        page: The athlete's browser tab.
    """
    goals = page.get_by_role("region", name="Goals")
    expect(goals.get_by_text(RACES_UNREADABLE)).to_be_visible()
    expect(goals.get_by_text(RACE_NAME)).to_have_count(0)


@then("the other sections show their values")
def others_show(page: Page) -> None:
    """Performance and constraints still show what is stored.

    Args:
        page: The athlete's browser tab.
    """
    performance = page.get_by_role("region", name="Performance")
    expect(performance.get_by_text(f"{REFERENCES['vma_kmh']:.1f} km/h")).to_be_visible()
    expect(performance.get_by_role("status")).to_have_count(0)
    constraints = page.get_by_role("region", name="Constraints and availability")
    expect(constraints.get_by_role("heading", name="Availability", exact=True)).to_be_visible()


@then(
    "the Training zones section lists each zone with its name, its heart rate range in bpm, "
    "its speed range in km/h and pace per km, and its power range in watts"
)
def zones_listed(page: Page) -> None:
    """Every zone shows by name, with its ranges computed from the references.

    Args:
        page: The athlete's browser tab.
    """
    zones = page.get_by_role("table", name="Training zones")
    expect(zones.get_by_role("rowheader")).to_have_text(ZONE_NAMES)
    for name, ranges in ZONE_ROWS.items():
        row = zones.get_by_role("row", name=re.compile(f"^{name}"))
        for shown, count in Counter(ranges).items():
            expect(row.get_by_text(shown, exact=True)).to_have_count(count)


@then("the Training zones section says the speed ranges need a VMA, and shows the other ranges")
def speed_needs_vma(page: Page) -> None:
    """The speed ranges name the VMA they need; heart rate and power still show.

    Args:
        page: The athlete's browser tab.
    """
    section = page.get_by_role("region", name="Training zones")
    expect(section.get_by_text(SPEED_NEEDS_VMA)).to_be_visible()
    threshold = section.get_by_role("row", name=re.compile("^4 Threshold"))
    expect(threshold.get_by_text("missing", exact=True)).to_have_count(2)
    expect(threshold.get_by_text("207 to 242 W", exact=True)).to_be_visible()
    expect(threshold.get_by_text("168 to 180 bpm", exact=True)).to_be_visible()


@given("the athlete's weight is recorded")
def weight_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete, with a weight.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE)


@given("the training references file is not valid")
def references_not_valid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete, then break its training references.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, HEART_RATE)
    (tmp_path / REFERENCES_FILE).write_text(BROKEN_JSON, encoding="utf-8")


@when(
    parsers.parse(
        "the athlete sets the weight to {kilograms:d} kg and saves the Morphology section"
    )
)
def sets_weight(page: Page, profile_view: str, kilograms: int) -> None:
    """Open the profile page, edit the Morphology section and save it.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        kilograms: The weight typed.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name="Edit Morphology").click()
    form = page.get_by_role("form", name="Morphology")
    form.get_by_label("Weight (kg)").fill(str(kilograms))
    form.get_by_role("button", name="Save").click()


@then(parsers.parse("the profile page shows {kilograms:d} kg with today's date"))
def weight_shown(page: Page, kilograms: int) -> None:
    """The weight saved shows, set today, and the form is closed.

    Args:
        page: The athlete's browser tab.
        kilograms: The weight saved.
    """
    morphology = page.get_by_role("region", name="Morphology")
    expect(morphology.get_by_text(f"{kilograms:.1f} kg", exact=True)).to_be_visible()
    today = dt.datetime.now().astimezone().date()
    expect(morphology.get_by_text(f"{today:%A} {today.day} {today:%B}", exact=True)).to_be_visible()
    expect(page.get_by_role("form", name="Morphology")).to_have_count(0)


@then("the Morphology section is refused for its weight, and nothing is saved")
def weight_refused(page: Page, profile_view: str, tmp_path: Path) -> None:
    """The form says why the weight is refused; the page read again keeps the old weight.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        tmp_path: Temporary directory of the test.
    """
    form = page.get_by_role("form", name="Morphology")
    expect(form.get_by_role("alert")).to_contain_text("weight_kg")
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    morphology = page.get_by_role("region", name="Morphology")
    expect(
        morphology.get_by_text(f"{PROFILE_REFERENCES['weight_kg']:.1f} kg", exact=True)
    ).to_be_visible()
    stored = json.loads((tmp_path / REFERENCES_FILE).read_text(encoding="utf-8"))
    assert stored == PROFILE_REFERENCES


@then("the save is refused naming the training references file, which is left as it was")
def references_refused(page: Page, tmp_path: Path) -> None:
    """The form names the file it cannot read, and the file keeps its content.

    Args:
        page: The athlete's browser tab.
        tmp_path: Temporary directory of the test.
    """
    form = page.get_by_role("form", name="Morphology")
    expect(form.get_by_role("alert")).to_contain_text(REFERENCES_FILE)
    assert (tmp_path / REFERENCES_FILE).read_text(encoding="utf-8") == BROKEN_JSON
