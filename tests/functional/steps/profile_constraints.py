"""Steps of the scenarios saving the Constraints and availability section of the profile.

The replanning scenarios save the section through the API, as the form sends it, over
the invented athlete of the replanning scenarios on its Wednesday; the refusal is driven
in the browser over the invented athlete of the profile scenarios.
"""

import datetime as dt
from http import HTTPStatus
from typing import Any

from playwright.sync_api import Page, expect
from pytest_bdd import given, then, when

from mycoach.api.app import API_PREFIX
from mycoach.constraints import CommitmentKind
from mycoach.days import WEEKDAY_ORDER
from tests.fixtures.replanning_scenario import (
    PRACTICE_DAY,
    SATURDAY,
    SHORT_DAY_MINUTES,
    constraints_with_practice_moved,
    constraints_with_short_day,
)
from tests.functional.product import CURRENT_WEEK, WEEK_REPLANS, Product
from tests.functional.replan_run import ReplanRun
from tests.functional.steps.profile import PROFILE_PAGE

BUILT_SCENARIOS = frozenset({"AC-1113", "AC-1114", "AC-1115"})
"""Scenarios whose behaviour is fully built and verified here."""

CONSTRAINTS_PATH = "/profile/constraints"
"""Path of the Constraints and availability section, saved with PUT."""

SECTION = "Constraints and availability"
"""Name of the section on the page."""

SATURDAY_SESSION_MINUTES = 25
"""Duration of the session the stored plan holds on Saturday."""

COMMITMENT_INCOMPLETE = "a duration above zero"
"""Part of what the form says when a commitment lasts no time."""


def _saves(product: Product, section: dict[str, Any]) -> None:
    """Save the section through the API; no replanning was asked for before.

    Args:
        product: The product's API.
        section: The section as the form sends it.
    """
    before = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert before.status_code == HTTPStatus.NOT_FOUND, before.text
    saved = product.client.put(f"{API_PREFIX}{CONSTRAINTS_PATH}", json=section)
    assert saved.status_code == HTTPStatus.OK, saved.text


def _sessions_on(plan: dict[str, Any], day: dt.date) -> list[dict[str, Any]]:
    """Keep the coached sessions of one day of a plan the API gives.

    Args:
        plan: The plan.
        day: The day.

    Returns:
        Its sessions.
    """
    return [s for s in plan["sessions"] if s["day"] == f"{day:%Y-%m-%d}"]


@given("a 25-minute session is planned on Saturday")
def saturday_session(product: Product) -> None:
    """The stored week holds the session on Saturday that the shorter day leaves no room for.

    Args:
        product: The product's API.
    """
    plan = product.get(CURRENT_WEEK)["checked"]["stored"]["plan"]
    minutes = [s["duration_minutes"] for s in _sessions_on(plan, SATURDAY)]
    assert minutes == [SATURDAY_SESSION_MINUTES]


@when(
    "the athlete moves the water-polo practice from Tuesday to Thursday and saves the "
    "Constraints and availability section"
)
def moves_practice(product: Product) -> None:
    """Save the section with the practice on Thursday, as recorded for the replanning.

    Args:
        product: The product's API.
    """
    _saves(product, constraints_with_practice_moved())


@when("the athlete sets Saturday to 20 minutes and saves the Constraints and availability section")
def shortens_saturday(product: Product) -> None:
    """Save the section with Saturday shortened, as recorded for the replanning.

    Args:
        product: The product's API.
    """
    _saves(product, constraints_with_short_day())


@when(
    "the athlete adds a weekly commitment of 0 minutes and saves the Constraints and "
    "availability section"
)
def adds_empty_commitment(page: Page, profile_view: str) -> None:
    """Add a commitment lasting 0 minutes in the form and try to save.

    The click goes through even when Save is disabled, as an athlete's click would, and
    then sends nothing.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name=f"Edit {SECTION}").click()
    form = page.get_by_role("form", name=SECTION)
    form.get_by_role("button", name="Add a weekly commitment").click()
    added = form.get_by_role("group", name="Weekly commitment 2")
    added.get_by_label("Name").fill("Invented gym class")
    added.get_by_role("group", name="Days").get_by_label("Friday").check()
    added.get_by_label("Duration (min)").fill("0")
    form.get_by_role("button", name="Save").click(force=True)


@then("the profile holds the practice on Thursday")
def practice_on_thursday(product: Product) -> None:
    """The profile read again holds the practice on Thursday only.

    Args:
        product: The product's API.
    """
    constraints = product.get("/profile")["constraints"]["constraints"]
    assert constraints["weekly_commitments"][0]["weekdays"] == [PRACTICE_DAY.value]


@then("the new version passes every rule with the practice on Thursday")
def passes_with_practice(replan_run: ReplanRun) -> None:
    """The version stored passes every rule and places the practice on Thursday.

    Args:
        replan_run: Run of the scenario.
    """
    checked = replan_run.result()["checked"]
    assert checked["report"]["violations"] == []
    practice_days = {
        WEEKDAY_ORDER[dt.date.fromisoformat(c["day"]).weekday()]
        for c in checked["stored"]["plan"]["commitments"]
        if c["kind"] == CommitmentKind.PRACTICE
    }
    assert PRACTICE_DAY in practice_days


@then("no session of the new version lasts more than 20 minutes on Saturday")
def saturday_short(replan_run: ReplanRun) -> None:
    """The version stored passes, and Saturday's sessions fit its 20 minutes.

    Args:
        replan_run: Run of the scenario.
    """
    checked = replan_run.result()["checked"]
    assert checked["report"]["violations"] == []
    on_saturday = _sessions_on(checked["stored"]["plan"], SATURDAY)
    assert sum(s["duration_minutes"] for s in on_saturday) <= SHORT_DAY_MINUTES


@then("the Constraints and availability section is refused for its duration, and nothing is saved")
def refused_duration(page: Page, profile_view: str) -> None:
    """The form says the duration must be above zero; the page read again lacks the class.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    form = page.get_by_role("form", name=SECTION)
    expect(form.get_by_text(COMMITMENT_INCOMPLETE, exact=False)).to_be_visible()
    expect(form.get_by_role("button", name="Save")).to_be_disabled()
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    section = page.get_by_role("region", name=SECTION)
    expect(section.get_by_role("listitem").first).to_be_visible()
    expect(section.get_by_text("Invented gym class")).to_have_count(0)
