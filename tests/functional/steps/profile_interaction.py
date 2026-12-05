"""Steps of the scenarios saving the Interaction preferences section of the profile.

The replanning scenario saves the section through the API, as the form sends it, over
the invented athlete of the replanning scenarios on its Wednesday, then asks for a
replanning: the replay of the recorded replanning proves the coach was given the
preferences, as only an identical request is answered. The choice in the form is driven
in the browser over the invented athlete of the profile scenarios.
"""

from http import HTTPStatus

from playwright.sync_api import Page, expect
from pytest_bdd import then, when

from mycoach.api.app import API_PREFIX
from tests.fixtures.replanning_scenario import SAVED_INTERACTION
from tests.functional.product import CURRENT_WEEK, WEEK_REPLANS, Product
from tests.functional.replan_run import ReplanRun
from tests.functional.steps.profile import PROFILE_PAGE

BUILT_SCENARIOS = frozenset({"AC-1119", "AC-1126"})
"""Scenarios whose behaviour is fully built and verified here."""

INTERACTION_PATH = "/profile/interaction"
"""Path of the Interaction preferences section, saved with PUT."""

SECTION = "Interaction preferences"
"""Name of the section on the page."""


@when(
    "the athlete sets the answer length to detailed and saves the Interaction preferences section"
)
def saves_detailed(product: Product) -> None:
    """Save the section as recorded for the replanning.

    Args:
        product: The product's API.
    """
    saved = product.client.put(f"{API_PREFIX}{INTERACTION_PATH}", json=SAVED_INTERACTION)
    assert saved.status_code == HTTPStatus.OK, saved.text


@when(
    "the athlete chooses short answers with the reasons on demand and saves the Interaction "
    "preferences section"
)
def chooses_short(page: Page, profile_view: str) -> None:
    """Choose short answers and reasons on demand in the form, and save.

    Args:
        page: The athlete's browser tab.
        profile_view: Address of the daily view.
    """
    page.goto(f"{profile_view}{PROFILE_PAGE}")
    page.get_by_role("button", name=f"Edit {SECTION}").click()
    form = page.get_by_role("form", name=SECTION)
    form.get_by_label("Answer length").select_option("short")
    form.get_by_label("Reasons").select_option("on_demand")
    form.get_by_role("button", name="Save").click()


@then("the profile holds the answer length detailed and the reasons always given")
def holds_detailed(product: Product) -> None:
    """The profile read again holds the preferences saved.

    Args:
        product: The product's API.
    """
    assert product.get("/profile")["interaction"]["preferences"] == SAVED_INTERACTION


@then("no replanning is asked for")
def no_replanning(product: Product) -> None:
    """Saving the preferences asks for no replanning: the next text follows them.

    Args:
        product: The product's API.
    """
    latest = product.client.get(f"{API_PREFIX}{WEEK_REPLANS}/latest")
    assert latest.status_code == HTTPStatus.NOT_FOUND, latest.text


@then("the coach is asked for detailed answers, and its new version is the plan")
def asked_detailed(replan_run: ReplanRun, product: Product) -> None:
    """The replanning ran on the recorded request, which carries the preferences.

    Args:
        replan_run: Run of the scenario.
        product: The product's API.
    """
    stored = replan_run.result()["checked"]["stored"]
    assert product.get(CURRENT_WEEK)["checked"]["stored"] == stored


@then("the Interaction preferences section shows short answers, reasons on demand")
def shows_short(page: Page) -> None:
    """The section, closed after the save, shows the choices.

    Args:
        page: The athlete's browser tab.
    """
    section = page.get_by_role("region", name=SECTION)
    expect(section.get_by_role("button", name=f"Edit {SECTION}")).to_be_visible()
    expect(section.get_by_text("short", exact=True)).to_be_visible()
    expect(section.get_by_text("on demand", exact=True)).to_be_visible()
