"""Steps of the scenarios saving the Health section of the profile.

The replanning scenario saves the section through the API, as the form sends it, over
the invented athlete of the replanning scenarios on its Wednesday; the replay of the
recorded replanning proves the planner read the area, as only an identical request is
answered. The refusal is driven in the browser over the invented athlete of the profile
scenarios.
"""

import re
from http import HTTPStatus

from playwright.sync_api import Page, expect
from pytest_bdd import then, when

from mycoach.api.app import API_PREFIX
from mycoach.facts import Sport
from tests.fixtures.replanning_scenario import REPLAN_NOON, SAVED_HEALTH
from tests.functional.product import WEEK_REPLANS, Product
from tests.functional.replan_run import ReplanRun
from tests.functional.steps.profile import PROFILE_PAGE

BUILT_SCENARIOS = frozenset({"AC-1116", "AC-1125"})
"""Scenarios whose behaviour is fully built and verified here."""

HEALTH_PATH = "/profile/health"
"""Path of the Health section, saved with PUT."""

SECTION = "Health"
"""Name of the section on the page."""

AREA_LABEL = re.compile("^Area")
"""Name of the choice of a body area, which the area chosen follows."""

AREA_WITHOUT_HISTORY = "Each body area needs its history."
"""What the form says when an area has no history."""


@when(
    "the athlete adds the ankle with recurrent sprains, currently fine, and saves the Health "
    "section"
)
def saves_health(product: Product) -> None:
    """Save the section as recorded for the replanning; none was asked for before.

    Args:
        product: The product's API.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    saved = product.client.put(f"{API_PREFIX}{HEALTH_PATH}", json=SAVED_HEALTH)
    assert saved.status_code == HTTPStatus.OK, saved.text


@when("the athlete adds the knee without its history and saves the Health section")
def area_without_history(page: Page, profile_view: str) -> None:
    """Add the knee in the form, leave its history empty, and try to save.

    The click goes through even when Save is disabled, as an athlete's click would, and
    then sends nothing.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name=f"Edit {SECTION}").click()
    form = page.get_by_role("form", name=SECTION)
    form.get_by_role("button", name="Add a body area").click()
    form.get_by_role("group", name="Body area 1").get_by_label(AREA_LABEL).select_option("knee")
    form.get_by_role("button", name="Save").click(force=True)


@then("the profile holds that area with its history and status")
def holds_area(product: Product) -> None:
    """The profile read again lists the area saved, with its history and status.

    Args:
        product: The product's API.
    """
    assert product.get("/profile")["health"]["areas"] == SAVED_HEALTH["areas"]


@then("the new version passes every rule and keeps a strength or mobility session")
def keeps_prevention(replan_run: ReplanRun) -> None:
    """The version stored passes, with a strength session from today on.

    Args:
        replan_run: Run of the scenario.
    """
    checked = replan_run.result()["checked"]
    assert checked["report"]["violations"] == []
    today = f"{REPLAN_NOON.date():%Y-%m-%d}"
    assert any(
        s["sport"] == Sport.STRENGTH and s["day"] >= today
        for s in checked["stored"]["plan"]["sessions"]
    )


@then("the Health section is refused for its history, and nothing is saved")
def refused_history(page: Page, profile_view: str) -> None:
    """The form says the area needs its history; the page read again lists no area.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    form = page.get_by_role("form", name=SECTION)
    expect(form.get_by_text(AREA_WITHOUT_HISTORY)).to_be_visible()
    expect(form.get_by_role("button", name="Save")).to_be_disabled()
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    section = page.get_by_role("region", name=SECTION)
    expect(section.get_by_role("listitem")).to_have_count(0)
