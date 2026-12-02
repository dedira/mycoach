"""Steps of `acceptance/daily-loop.feature`.

The athlete's browser opens the daily view, whose chat asks the debrief question; what
the coach lists is read from the route the daily view reads. Activities and reported
efforts come from the load steps, messages from the understanding steps, and opening
the app from the effort tap steps.
"""

from typing import Any

from playwright.sync_api import Page, Response, expect
from pytest_bdd import parsers, then

from mycoach.api.app import API_PREFIX
from mycoach.debrief import EFFORT_QUESTION
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import RECORDED_WEEK, VIRTUAL_RIDE
from tests.functional.product import TODAY, Product

BUILT_SCENARIOS = frozenset({"AC-306", "AC-307"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

QUESTION = "Coach's question"
"""Accessible name of the debrief question in the chat of the daily view."""


def is_today_read(response: Response) -> bool:
    """Tell whether a response answers the daily view's read of what is due today.

    Args:
        response: A response the browser received.

    Returns:
        Whether it answers that read.
    """
    return response.url.endswith(f"{API_PREFIX}{TODAY}")


def debrief_of(product: Product) -> dict[str, Any]:
    """Read the debrief, as the daily view does.

    Args:
        product: The product's API.

    Returns:
        The activities waiting for an effort and the question asking it.
    """
    debrief: dict[str, Any] = product.get(TODAY)["debrief"]
    return debrief


@then("the coach lists the other activities of the last 7 days, newest day first")
def lists_unrated(product: Product) -> None:
    """Every recorded activity but the rated ride waits for an effort, newest first.

    Args:
        product: The product's API.
    """
    unrated = [
        parse_activity(load_garmin_payload(name)) for name in RECORDED_WEEK if name != VIRTUAL_RIDE
    ]
    newest_first = sorted(unrated, key=lambda activity: activity.start_local, reverse=True)
    expected = [(f"{activity.start_local:%Y-%m-%d}", activity.sport) for activity in newest_first]
    debrief = debrief_of(product)
    every = debrief["to_ask"] + debrief["cannot_reach"]
    waiting = sorted(every, key=lambda session: session["day"], reverse=True)
    assert [(session["day"], session["sport"]) for session in waiting] == expected
    for listed in (debrief["to_ask"], debrief["cannot_reach"]):
        days = [session["day"] for session in listed]
        assert days == sorted(days, reverse=True)


@then("the chat of the daily view asks for their perceived effort in a single question")
def single_question(page: Page) -> None:
    """The chat opens on one question for every activity listed.

    Args:
        page: The athlete's browser tab.
    """
    question = page.get_by_role("article", name=QUESTION)
    expect(question).to_contain_text(EFFORT_QUESTION)


@then(parsers.parse('the chat of the daily view gives the example answer "{answer}"'))
def example_given(page: Page, answer: str) -> None:
    """The question in the chat carries the example answer, as the athlete can send it.

    Args:
        page: The athlete's browser tab.
        answer: The example the scenario expects, also sent by the next step.
    """
    question = page.get_by_role("article", name=QUESTION)
    expect(question.locator("q")).to_have_text(answer)


@then("the coach has nothing to debrief")
def nothing_due(product: Product) -> None:
    """No activity waits for an effort or holds an estimate, and no question is asked.

    Args:
        product: The product's API.
    """
    debrief = debrief_of(product)
    assert debrief["to_ask"] == []
    assert debrief["estimated"] == []
    assert debrief["cannot_reach"] == []
    assert debrief["ask"] is None


@then("the chat of the daily view no longer asks it once the app is opened again")
def no_question(page: Page) -> None:
    """The chat, opened again, shows no debrief question.

    Args:
        page: The athlete's browser tab, on the daily view.
    """
    with page.expect_response(is_today_read):
        page.reload()
    expect(page.get_by_label("Message to the coach")).to_be_visible()
    expect(page.get_by_role("article", name=QUESTION)).to_have_count(0)
