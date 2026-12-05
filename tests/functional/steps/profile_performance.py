"""Steps of the scenarios saving the Performance section of the profile.

The page's form is driven in the browser over the invented athlete of the profile
scenarios; the load and the replanning scenarios save the section through the API, as the
form sends it, over their own invented athletes.
"""

import datetime as dt
import re
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, then, when

from mycoach.api.app import API_PREFIX
from tests.fixtures.replanning_scenario import SAVED_PERFORMANCE
from tests.functional.product import WEEK_REPLANS, Product
from tests.functional.steps.load import LoadRun, compute
from tests.functional.steps.profile import (
    HEART_RATE,
    PROFILE_PAGE,
    ZONE_REFERENCES,
    store_profile,
)

BUILT_SCENARIOS = frozenset(
    {"AC-1107", "AC-1108", "AC-1109", "AC-1121", "AC-1127", "AC-1128", "AC-125"}
)
"""Scenarios whose behaviour is fully built and verified here."""

PERFORMANCE_PATH = "/profile/performance"
"""Path of the Performance section, saved with PUT."""

DATED_HEART_RATE = {
    **HEART_RATE,
    "lactate_threshold_bpm": 170,
    "max_bpm_tested_on": "2025-10-12",
    "resting_bpm_tested_on": "2025-11-01",
    "lactate_threshold_bpm_tested_on": "2025-10-13",
}
"""Invented heart rate file, each reference with the day it was tested, before today
whatever the day the scenario runs."""

DATED_REFERENCES = {
    "ftp_w": 230,
    "ftp_tested_on": "2025-11-02",
    "vma_kmh": 16.0,
    "vma_tested_on": "2025-09-20",
}
"""Invented training references, each with the day it was tested."""

PAST_REFERENCES = {**ZONE_REFERENCES, "tested_on": "2025-12-01"}
"""Invented training references with one date of all the tests, before today whatever the
day the scenario runs, as the form never saves a test day after today."""

TESTED_DAYS = {
    "190 bpm": "Sunday, 12 October 2025",
    "50 bpm": "Saturday, 1 November 2025",
    "170 bpm": "Monday, 13 October 2025",
    "230 W": "Sunday, 2 November 2025",
    "16.0 km/h": "Saturday, 20 September 2025",
}
"""Each reference the page shows, with how it writes the day it was tested, a day of a year
before the one the scenario runs in."""

RECORDED_POWER = "230 W"
"""How the page writes the recorded threshold power."""

SAVED_POWER = "250 W"
"""How the page writes the threshold power the athlete saves, tested the same day."""

SECTION_FILES = ("heart_rate.json", "training-references.json")
"""The files the Performance section writes, in the test's folder."""

POWER_ZONES_AT_250_W = {
    "1 Recovery": "up to 138 W",
    "4 Threshold": "225 to 263 W",
    "6 Anaerobic": "above 300 W",
}
"""Power ranges of some zones from a threshold power of 250 watts, worked out by hand."""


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


def _performance(page: Page) -> Any:
    """Find the Performance section of the page.

    Args:
        page: The athlete's browser tab.

    Returns:
        The section.
    """
    return page.get_by_role("region", name="Performance")


def _dated_as_recorded(page: Page, days: dict[str, str]) -> None:
    """Each reference shows beside the day it was tested, on its own line.

    Args:
        page: The athlete's browser tab.
        days: Each reference as the page writes it, with the day it was tested.
    """
    section = _performance(page)
    for value, day in days.items():
        line = section.get_by_role("definition").filter(has_text=re.compile(f"^{value}, "))
        expect(line).to_have_text(f"{value}, tested {day}")


def _sets(page: Page, profile_view: str, label: str, value: int) -> None:
    """Open the Performance form, type one reference, and save.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        label: The label of the reference's field.
        value: The value typed.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name="Edit Performance").click()
    form = page.get_by_role("form", name="Performance")
    form.get_by_label(label, exact=True).fill(str(value))
    form.get_by_role("button", name="Save").click()


@given(
    parsers.parse(
        "the athlete's performance references are recorded with a threshold power of "
        "{watts:d} watts"
    )
)
def threshold_power_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watts: int) -> None:
    """Store the invented athlete, with the threshold power named and dated heart rates.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        watts: The threshold power.
    """
    store_profile(tmp_path, monkeypatch, DATED_HEART_RATE, {**PAST_REFERENCES, "ftp_w": watts})


@given(
    parsers.parse(
        "the athlete's performance references are recorded with a maximal heart rate of {bpm:d} bpm"
    )
)
def max_heart_rate_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bpm: int) -> None:
    """Store the invented athlete, with the maximal heart rate named and dated heart rates.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        bpm: The maximal heart rate.
    """
    store_profile(tmp_path, monkeypatch, {**DATED_HEART_RATE, "max_bpm": bpm}, PAST_REFERENCES)


@given("the athlete's performance references are recorded, each with the day it was tested")
def dated_references(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Store the invented athlete, each reference with its own day.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
    """
    store_profile(tmp_path, monkeypatch, DATED_HEART_RATE, DATED_REFERENCES)


@when(
    parsers.parse(
        "the athlete sets the threshold power to {watts:d} watts and saves the Performance section"
    )
)
def sets_threshold_power(page: Page, profile_view: str, watts: int) -> None:
    """Type the threshold power in the form, dated today as the form starts, and save.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        watts: The threshold power typed.
    """
    _sets(page, profile_view, "Threshold power (W)", watts)
    expect(page.get_by_role("form", name="Performance")).to_have_count(0)


@when(
    parsers.parse(
        "the athlete sets the resting heart rate to {bpm:d} bpm and saves the Performance section"
    )
)
def sets_resting_heart_rate(page: Page, profile_view: str, bpm: int) -> None:
    """Type the resting heart rate in the form and save.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
        bpm: The resting heart rate typed.
    """
    _sets(page, profile_view, "Resting heart rate (bpm)", bpm)


@when(
    parsers.parse(
        "the athlete saves the Performance section with a threshold power of {watts:d} watts"
    )
)
def saves_threshold_power(load_dir: Path, load_run: LoadRun, product: Product, watts: int) -> None:
    """Save the section as the form sends it: what the page shows, the power tested today.

    A heart rate recorded without its day is dated today, as the athlete would type it.

    Then the load is read again.

    Args:
        load_dir: Data directory.
        load_run: Run of the scenario.
        product: The product's API.
        watts: The threshold power saved.
    """
    shown = product.get("/profile")["performance"]
    today = f"{dt.datetime.now().astimezone().date():%Y-%m-%d}"
    body = {
        "max_heart_rate": {
            "bpm": shown["max_heart_rate_bpm"],
            "tested_on": shown["max_heart_rate_tested_on"] or today,
        },
        "resting_heart_rate": {
            "bpm": shown["resting_heart_rate_bpm"],
            "tested_on": shown["resting_heart_rate_tested_on"] or today,
        },
        "lactate_threshold_heart_rate": None,
        "coefficient_set": shown["coefficient_set"],
        "threshold_power": {"watts": watts, "tested_on": today},
        "maximal_aerobic_speed": None,
    }
    saved = product.client.put(f"{API_PREFIX}{PERFORMANCE_PATH}", json=body)
    assert saved.status_code == HTTPStatus.OK, saved.text
    assert saved.json()["performance"]["threshold_power_w"] == watts
    compute(load_dir, load_run, product)


@when("the Performance section is saved with the threshold power tested tomorrow")
def saves_tested_tomorrow(tmp_path: Path, product: Product, refused_save: RefusedSave) -> None:
    """Send the section as recorded, the threshold power dated the day after today.

    The browser's date field stops such a day, so it is sent to the API, as any client
    could send it.

    Args:
        tmp_path: Temporary directory of the test.
        product: The product's API.
        refused_save: Holds the files before the save and the answer.
    """
    tomorrow = dt.datetime.now().astimezone().date() + dt.timedelta(days=1)
    beats = DATED_HEART_RATE
    body = {
        "max_heart_rate": {"bpm": beats["max_bpm"], "tested_on": beats["max_bpm_tested_on"]},
        "resting_heart_rate": {
            "bpm": beats["resting_bpm"],
            "tested_on": beats["resting_bpm_tested_on"],
        },
        "lactate_threshold_heart_rate": {
            "bpm": beats["lactate_threshold_bpm"],
            "tested_on": beats["lactate_threshold_bpm_tested_on"],
        },
        "coefficient_set": beats["coefficient_set"],
        "threshold_power": {"watts": 250, "tested_on": f"{tomorrow:%Y-%m-%d}"},
        "maximal_aerobic_speed": {
            "kmh": DATED_REFERENCES["vma_kmh"],
            "tested_on": DATED_REFERENCES["vma_tested_on"],
        },
    }
    refused_save.before = {name: (tmp_path / name).read_bytes() for name in SECTION_FILES}
    refused_save.answer = product.client.put(f"{API_PREFIX}{PERFORMANCE_PATH}", json=body)


@when("the athlete saves a new threshold power from the Performance section")
def saves_new_threshold_power(product: Product) -> None:
    """Save the section as recorded for the replanning that follows it.

    No replanning was asked for before, so the one found after comes from the save.

    Args:
        product: The product's API.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    saved = product.client.put(f"{API_PREFIX}{PERFORMANCE_PATH}", json=SAVED_PERFORMANCE)
    assert saved.status_code == HTTPStatus.OK, saved.text


@then(
    parsers.parse(
        "the power ranges of the Training zones section are computed from {watts:d} watts"
    )
)
def power_zones_from(page: Page, watts: int) -> None:
    """The power column of the zones follows the threshold power saved.

    Args:
        page: The athlete's browser tab.
        watts: The threshold power saved.
    """
    expect(_performance(page).get_by_text(f"{watts} W", exact=True)).to_be_visible()
    zones = page.get_by_role("table", name="Training zones")
    for name, power in POWER_ZONES_AT_250_W.items():
        row = zones.get_by_role("row", name=re.compile(f"^{name}"))
        expect(row.get_by_text(power, exact=True)).to_be_visible()


@then("the Performance section is refused for its resting heart rate, and nothing is saved")
def resting_refused(page: Page, profile_view: str) -> None:
    """The form says why; the page read again keeps the resting heart rate it had.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    form = page.get_by_role("form", name="Performance")
    expect(form.get_by_role("alert")).to_contain_text("resting_heart_rate")
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    resting = f"{HEART_RATE['resting_bpm']} bpm"
    expect(_performance(page).get_by_text(resting, exact=True)).to_be_visible()


@then("the Performance section shows each reference with the day it was tested")
def each_reference_dated(page: Page) -> None:
    """Every reference shows beside the day it was tested.

    Args:
        page: The athlete's browser tab.
    """
    _dated_as_recorded(page, TESTED_DAYS)


@then("each reference of the Performance section keeps the day it was tested")
def each_day_kept(page: Page) -> None:
    """The page read again dates every reference as before the save.

    Args:
        page: The athlete's browser tab.
    """
    kept = {value: day for value, day in TESTED_DAYS.items() if value != RECORDED_POWER}
    _dated_as_recorded(page, {**kept, SAVED_POWER: TESTED_DAYS[RECORDED_POWER]})


@then("the save is refused naming the threshold power, and no file of the section changes")
def tested_tomorrow_refused(tmp_path: Path, refused_save: RefusedSave) -> None:
    """The API answers 422 naming the reference; both files hold what they held.

    Args:
        tmp_path: Temporary directory of the test.
        refused_save: Holds the files before the save and the answer.
    """
    answer = refused_save.answer
    assert answer.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, answer.text
    assert "threshold_power" in answer.json()["detail"]
    after = {name: (tmp_path / name).read_bytes() for name in SECTION_FILES}
    assert after == refused_save.before
