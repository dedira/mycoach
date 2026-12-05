"""Steps of the brief of the day, driven in a headless browser on the built app.

The invented athlete is the one of the replanning scenarios, on the Wednesday of the
week the model proposed; the replanning that follows a skipped session was recorded once.
"""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import parsers, then, when

from mycoach.application.settings import DEFAULT_WEB_DIR, WEB_DIR_ENV
from mycoach.facts import SessionFact, SessionStatus, SkippedSessionFact
from mycoach.journal import LocalJournal
from mycoach.plan_store import LocalPlanStore
from mycoach.write_lock import WriteLock
from tests.fixtures.replanning_scenario import REPLAN_NOON, WEEK_START, wednesday_session
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.daily_view import served_daily_view
from tests.functional.product import Product

BUILT_SCENARIOS = frozenset({"AC-300", "AC-315", "AC-316", "AC-317"})
"""Scenarios fully built and verified here."""

ANSWER_TIMEOUT_MS = 10_000
"""Longest wait for the brief to show what a tap recorded."""

REPLAN_TIMEOUT_MS = 30_000
"""Longest wait for the week strip to show a replanning made by itself."""


@pytest.fixture
def brief_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve the daily view over the invented athlete of the replanning scenarios.

    Args:
        tmp_path: Temporary directory of the test, already prepared by a Given step.
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The address of the daily view.
    """
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        yield address


def _data(tmp_path: Path) -> Path:
    """Name the data folder of the invented athlete.

    Args:
        tmp_path: Temporary directory of the test.

    Returns:
        The folder.
    """
    return tmp_path / "data"


@when("the athlete opens the app on that Wednesday")
def opens_on_wednesday(page: Page, brief_view: str, mistral: SimulatedMistral) -> None:
    """Open the daily view in the athlete's browser.

    Args:
        page: The athlete's browser tab.
        brief_view: Address of the daily view.
        mistral: The simulated model, replaying the recorded answers.
    """
    page.goto(brief_view)


@then(
    "the brief shows Wednesday's session of the latest version, with why it is there and how"
    " to run it"
)
def shows_brief(page: Page) -> None:
    """The brief holds the session planned on Wednesday, its purpose and its description.

    Args:
        page: The athlete's browser tab.
    """
    session = wednesday_session()
    card = page.get_by_role("article", name=session.title)
    expect(card).to_contain_text(f"Why today: {session.purpose}")
    expect(card).to_contain_text(session.description)


@when(
    parsers.parse(
        "the athlete says from the brief they did Wednesday's session, with an effort of {effort:d}"
    )
)
def says_done(page: Page, effort: int) -> None:
    """Tap Done, then the effort, and wait until the brief says it is done.

    Args:
        page: The athlete's browser tab.
        effort: The effort tapped.
    """
    card = page.get_by_role("article", name=wednesday_session().title)
    card.get_by_role("button", name="Done").click()
    card.get_by_role("button", name=f"Effort {effort} of 10,").click()
    expect(card.get_by_role("button", name="Done")).to_have_count(0, timeout=ANSWER_TIMEOUT_MS)


@then(parsers.parse("the session is recorded as done today with an effort of {effort:d}"))
def recorded_done(tmp_path: Path, effort: int) -> None:
    """The journal holds one session reported today, of the session's sport.

    Args:
        tmp_path: Temporary directory of the test.
        effort: The effort tapped.
    """
    data = _data(tmp_path)
    [fact] = LocalJournal(data, WriteLock(data)).facts()
    assert isinstance(fact, SessionFact)
    assert fact.status is SessionStatus.REPORTED
    assert (fact.day, fact.sport, fact.effort) == (
        REPLAN_NOON.date(),
        wednesday_session().sport,
        effort,
    )


@then("the brief says it is done, and the coach does not plan the week again")
def not_planned_again(
    page: Page, tmp_path: Path, product: Product, mistral: SimulatedMistral
) -> None:
    """The brief shows Done, no model was called and the plan keeps its only version.

    Args:
        page: The athlete's browser tab.
        tmp_path: Temporary directory of the test.
        product: The product's API, whose jobs are awaited at the end.
        mistral: The simulated model.
    """
    card = page.get_by_role("article", name=wednesday_session().title)
    expect(card.get_by_text("Done", exact=True)).to_be_visible()
    expect(card.get_by_role("button")).to_have_count(0)
    data = _data(tmp_path)
    assert [v.version for v in LocalPlanStore(data, WriteLock(data)).versions(WEEK_START)] == [1]
    assert mistral.requests == 0


@when("the athlete skips Wednesday's session from the brief")
def skips(page: Page) -> None:
    """Tap Skipped and wait until the brief says it is skipped.

    Args:
        page: The athlete's browser tab.
    """
    card = page.get_by_role("article", name=wednesday_session().title)
    card.get_by_role("button", name="Skipped").click()
    expect(card.get_by_role("button", name="Skipped")).to_have_count(0, timeout=ANSWER_TIMEOUT_MS)


@then("the session is recorded as skipped today")
def recorded_skipped(tmp_path: Path) -> None:
    """The journal holds one session skipped today, of the session's sport.

    Args:
        tmp_path: Temporary directory of the test.
    """
    data = _data(tmp_path)
    [fact] = LocalJournal(data, WriteLock(data)).facts()
    assert isinstance(fact, SkippedSessionFact)
    assert (fact.day, fact.sport) == (REPLAN_NOON.date(), wednesday_session().sport)


@then("the week strip shows the rest of the week planned again by the coach")
def strip_replanned(page: Page, mistral: SimulatedMistral) -> None:
    """The strip follows the replanning the coach asked for by itself, to its new version.

    Args:
        page: The athlete's browser tab.
        mistral: The simulated model, asked once, by that replanning.
    """
    strip = page.get_by_role("region", name=re.compile("^This week"))
    expect(strip.get_by_text("Version 2, by the coach")).to_be_visible(timeout=REPLAN_TIMEOUT_MS)
    assert mistral.requests == 1


@then("the new version does not plan that session again on Wednesday")
def not_again(tmp_path: Path) -> None:
    """No session of the skipped one's sport is in its part of Wednesday in the new version.

    The rest of the day stays available for another session, as the replanning says.

    Args:
        tmp_path: Temporary directory of the test.
    """
    data = _data(tmp_path)
    latest = LocalPlanStore(data, WriteLock(data)).latest(WEEK_START)
    assert latest is not None
    skipped = wednesday_session()
    again = [
        s
        for s in latest.plan.sessions
        if s.day == REPLAN_NOON.date() and s.sport is skipped.sport and s.slot is skipped.slot
    ]
    assert again == []


@when("the athlete says from the brief they do something else today")
def something_else(page: Page) -> None:
    """Tap Something else on Wednesday's session.

    Args:
        page: The athlete's browser tab.
    """
    card = page.get_by_role("article", name=wednesday_session().title)
    card.get_by_role("button", name="Something else").click()


@then(parsers.parse('the chat shows its box starting with "{words}", for the athlete to complete'))
def chat_prefilled(page: Page, words: str, mistral: SimulatedMistral) -> None:
    """The chat tab is shown, its box holds the words and has the focus; nothing is sent.

    Args:
        page: The athlete's browser tab.
        words: The words the box starts with.
        mistral: The simulated model, never called.
    """
    expect(page.get_by_role("tab", name="Chat")).to_have_attribute("aria-selected", "true")
    box = page.get_by_role("textbox", name="Message to the coach")
    expect(box).to_have_value(words)
    expect(box).to_be_focused()
    assert mistral.requests == 0
