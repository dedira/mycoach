"""Steps of the scenarios saving the sports of the Profile section.

The replanning scenario saves the section through the API, as the form sends it, over
the invented athlete of the replanning scenarios on its Wednesday; the replay of the
recorded replanning proves the planner read the sports, as only an identical request is
answered. The refusal is driven in the browser over the invented athlete of the profile
scenarios, and sent to the API too. The usual running volume is read on the Wednesday of
the replanning scenarios, whose recorded runs give it by hand.
"""

import os
from http import HTTPStatus
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, expect
from pytest_bdd import parsers, then, when

from mycoach.api.app import API_PREFIX
from mycoach.application.settings import SPORTS_ENV
from tests.fixtures.replanning_scenario import SAVED_SPORTS
from tests.functional.product import WEEK_REPLANS, Product
from tests.functional.steps.profile import PROFILE_PAGE, RefusedSave

BUILT_SCENARIOS = frozenset({"AC-1103", "AC-1124", "AC-1130", "AC-1131"})
"""Scenarios whose behaviour is fully built and verified here."""

SPORTS_PATH = "/profile/sports"
"""Path of the sports of the Profile section, saved with PUT."""

SECTION = "Profile"
"""Name of the section on the page."""

RUNNING_GOAL_WITHOUT_LEVEL = {"sports": [{"sport": "running", "role": "goal", "level": None}]}
"""The section sent with running a goal sport and no level."""

GOAL_WITHOUT_LEVEL = "Each goal sport needs a level."
"""What the form says when a goal sport has no level."""


@when(
    "the athlete makes trail running the goal at an intermediate level, cycling and strength "
    "cross-training and water-polo a fixed commitment, and saves the Profile section"
)
def saves_sports(product: Product) -> None:
    """Save the sports as recorded for the replanning; none was asked for before.

    Args:
        product: The product's API.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    saved = product.client.put(f"{API_PREFIX}{SPORTS_PATH}", json=SAVED_SPORTS)
    assert saved.status_code == HTTPStatus.OK, saved.text


@when("the athlete makes running a goal sport without a level and saves the Profile section")
def goal_without_level(page: Page, profile_view: str) -> None:
    """Make running a goal in the form, leave its level unsaid, and try to save.

    The click goes through even when Save is disabled, as an athlete's click would, and
    then sends nothing.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name=f"Edit {SECTION}").click()
    form = page.get_by_role("form", name=SECTION)
    form.get_by_label("Role of Running").select_option("goal")
    form.get_by_role("button", name="Save").click(force=True)


@then("the profile holds each sport with its role, and the level of the goal sport")
def holds_sports(product: Product) -> None:
    """The profile read again lists the sports saved, each with its role and level.

    Args:
        product: The product's API.
    """
    assert product.get("/profile")["profile"]["sports"] == SAVED_SPORTS["sports"]


@then("the Profile section is refused for its level, and nothing is saved")
def refused_level(page: Page, profile_view: str) -> None:
    """The form says the goal sport needs a level; the page read again lists no sport.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    form = page.get_by_role("form", name=SECTION)
    expect(form.get_by_text(GOAL_WITHOUT_LEVEL)).to_be_visible()
    expect(form.get_by_role("button", name="Save")).to_be_disabled()
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    section = page.get_by_role("region", name=SECTION)
    expect(section.get_by_role("listitem")).to_have_count(0)


@when("the Profile section is sent with running a goal sport without a level")
def sends_goal_without_level(product: Product, refused_save: RefusedSave) -> None:
    """Send the section straight to the API, running a goal sport without its level.

    Args:
        product: The product's API.
        refused_save: Holds the answer.
    """
    refused_save.answer = product.client.put(
        f"{API_PREFIX}{SPORTS_PATH}", json=RUNNING_GOAL_WITHOUT_LEVEL
    )


@then("the save is refused naming the level, and no sports file is written")
def level_refused_by_the_api(refused_save: RefusedSave) -> None:
    """The API answers 422 naming the level; the sports file still does not exist.

    Args:
        refused_save: Holds the answer.
    """
    answer = refused_save.answer
    assert answer.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, answer.text
    assert "level: a goal sport needs a level" in answer.json()["detail"]
    assert not Path(os.environ[SPORTS_ENV]).exists()


@when("the athlete reads the profile", target_fixture="profile")
def reads_profile(product: Product) -> dict[str, Any]:
    """Read the profile the page shows.

    Args:
        product: The product's API.

    Returns:
        The profile.
    """
    profile: dict[str, Any] = product.get("/profile")
    return profile


@then(parsers.parse("the Profile section gives a usual running volume of {km:g} km a week"))
def usual_volume(profile: dict[str, Any], km: float) -> None:
    """The volume is the runs before Monday over the days the history covers, by hand.

    On Wednesday 16 January 2030, the four weeks before Monday 14 January reach back to
    17 December, but the recorded history starts on 2 January: 12 days. The runs of 2
    and 3 January, 12.649 and 7.694 km, make 20.343 km, so 20.343 * 7 / 12 = 11.9 km.

    Args:
        profile: The profile read.
        km: The volume expected.
    """
    assert profile["profile"]["running_volume_km"] == km
