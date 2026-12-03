"""Steps of `acceptance/daily-loop.feature` about the water-polo rows of the activities table.

The athlete's browser opens the daily view served by the API, adds a water-polo session
from its form, corrects or removes a row. The days the scenarios name are the latest
ones on or before today, so every session is in the past, as the form requires. The
model is replaced at its real address, to show that no request reaches it.
"""

import calendar
import datetime as dt
import re
import uuid
from pathlib import Path

from playwright.sync_api import Locator, Page, expect
from pytest_bdd import given, parsers, then, when

from mycoach.application.settings import write_lock
from mycoach.facts import Intensity, SessionFact, SessionStatus, Sport, WaterPoloKind
from mycoach.journal import LocalJournal
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.product import LOAD, Product

BUILT_SCENARIOS = frozenset(
    {"AC-324", "AC-325", "AC-327", "AC-328", "AC-329", "AC-330", "AC-332", "AC-333"}
)
"""Scenarios of the feature whose behaviour is fully built and verified here."""

SESSIONS = "/water-polo/sessions"
"""Route adding a water-polo session."""

WEEKDAYS = {name: place for place, name in enumerate(calendar.day_name)}
"""Place in the week of each day a scenario may name, Monday first."""

SAVED_TIMEOUT_MS = 10_000
"""Longest wait for the daily view to say a session is saved."""


def _day(name: str) -> dt.date:
    """Find the latest day of that name, today or before.

    Args:
        name: The day, as the scenario names it.

    Returns:
        The day.
    """
    today = dt.datetime.now().astimezone().date()
    return today - dt.timedelta(days=(today.weekday() - WEEKDAYS[name]) % 7)


def _open(page: Page, app_view: str) -> None:
    """Open the daily view, unless the athlete has it open already.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
    """
    if not page.url.startswith(app_view):
        page.goto(app_view)


def _table(page: Page) -> Locator:
    """Find the activities table.

    Args:
        page: The athlete's browser tab.

    Returns:
        The table.
    """
    return page.get_by_role("table", name="Activities")


def _rows(page: Page, kind: str) -> Locator:
    """Find the water-polo rows of a kind.

    Args:
        page: The athlete's browser tab.
        kind: Practice or match, as the scenario says it.

    Returns:
        The rows.
    """
    return _table(page).get_by_role("row").filter(has_text=f"Water-polo {kind}")


def _badge(page: Page, kind: str, day: str) -> Locator:
    """Find the effort badge of a water-polo row.

    Args:
        page: The athlete's browser tab.
        kind: Practice or match.
        day: The day, as the scenario names it.

    Returns:
        The badge, which opens the row's editor.
    """
    name = re.compile(rf"^Water-polo {kind}, {day} .*Correct it$")
    return _table(page).get_by_role("button", name=name)


def _add_through_api(product: Product, minutes: int, effort: int, day: str) -> None:
    """Add a water-polo practice as the form does.

    Args:
        product: The product's API.
        minutes: Its duration.
        effort: Its effort.
        day: The day named.
    """
    product.post(
        SESSIONS,
        {
            "session_id": str(uuid.uuid4()),
            "day": _day(day).isoformat(),
            "water_polo_kind": WaterPoloKind.PRACTICE,
            "duration_minutes": minutes,
            "effort": effort,
        },
    )


def _tap_save(scope: Locator, minutes: int, effort: int) -> None:
    """Type a duration, tap an effort and tap Save.

    Args:
        scope: The form or editor.
        minutes: The duration.
        effort: The effort.
    """
    scope.get_by_role("spinbutton", name="Duration in minutes").fill(str(minutes))
    scope.get_by_role("button", name=re.compile(rf"^Effort {effort} of 10")).click()
    scope.get_by_role("button", name="Save").click()


def _save(page: Page, scope: Locator, minutes: int, effort: int) -> None:
    """Type a duration, tap an effort and save, then wait until it is said saved.

    Args:
        page: The athlete's browser tab.
        scope: The form or editor.
        minutes: The duration.
        effort: The effort.
    """
    _tap_save(scope, minutes, effort)
    saved = page.get_by_role("status").filter(has_text=f"{minutes} min, effort {effort}/10.")
    expect(saved).to_be_visible(timeout=SAVED_TIMEOUT_MS)


@given("no water-polo session was reported yet")
def none_reported(load_dir: Path) -> None:
    """Start without any fact.

    Args:
        load_dir: Data directory, with the rules of the load steps.
    """
    assert LocalJournal(load_dir, write_lock()).facts() == []


@given(parsers.parse("a {minutes:d}-minute water-polo practice was reported for {day}"))
def practice_reported(load_dir: Path, product: Product, minutes: int, day: str) -> None:
    """Add a practice from the table, rated 6, before the scenario.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        product: The product's API.
        minutes: Its duration.
        day: The day named.
    """
    _add_through_api(product, minutes, 6, day)


@given(
    parsers.parse(
        "a {minutes:d}-minute water-polo practice with an effort of {effort:d} was added for {day}"
    )
)
def practice_added(load_dir: Path, product: Product, minutes: int, effort: int, day: str) -> None:
    """Add a practice from the table before the scenario.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        product: The product's API.
        minutes: Its duration.
        effort: Its effort.
        day: The day named.
    """
    _add_through_api(product, minutes, effort, day)


@given(
    parsers.parse(
        "the athlete reported a {minutes:d}-minute water-polo match on {day} at high intensity"
        " in a message"
    )
)
def match_told(load_dir: Path, minutes: int, day: str) -> None:
    """Record the match as the extraction of such a message records it.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        minutes: Its duration.
        day: The day named.
    """
    told = SessionFact(
        message_id="message",
        status=SessionStatus.REPORTED,
        day=_day(day),
        sport=Sport.WATER_POLO,
        label=None,
        duration_minutes=minutes,
        intensity=Intensity.HIGH,
        effort=None,
        in_group=None,
        water_polo_kind=WaterPoloKind.MATCH,
    )
    LocalJournal(load_dir, write_lock()).record_facts([told])


@when(parsers.parse("the athlete adds a water-polo {kind} for {day} from the activities table"))
def opens_form(page: Page, app_view: str, mistral: SimulatedMistral, kind: str, day: str) -> None:
    """Open the form, then pick the day and the kind.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        mistral: The simulated model, which no step of the scenario may call.
        kind: Practice or match.
        day: The day named.
    """
    _open(page, app_view)
    page.get_by_role("button", name="Add a water-polo session").click()
    form = page.get_by_role("form", name="Add a water-polo session")
    form.get_by_label("Day").fill(_day(day).isoformat())
    form.get_by_role("button", name=kind.capitalize()).click()


@then("the duration is empty")
def duration_empty(page: Page) -> None:
    """The form starts without a duration.

    Args:
        page: The athlete's browser tab.
    """
    expect(page.get_by_role("spinbutton", name="Duration in minutes")).to_have_value("")


@then(parsers.parse("the duration is {minutes:d} minutes"))
def duration_is(page: Page, minutes: int) -> None:
    """The form shows that duration.

    Args:
        page: The athlete's browser tab.
        minutes: The duration.
    """
    expect(page.get_by_role("spinbutton", name="Duration in minutes")).to_have_value(str(minutes))


@when("the athlete taps minus twice")
def minus_twice(page: Page) -> None:
    """Move the duration down twice.

    Args:
        page: The athlete's browser tab.
    """
    minus = page.get_by_role("button", name="Minus 5 minutes")
    minus.click()
    minus.click()


@when(
    parsers.parse(
        "the athlete sets the duration to {minutes:d} minutes and taps an effort of {effort:d}"
    )
)
def fills_form(page: Page, minutes: int, effort: int) -> None:
    """Type the duration, tap the effort and save the session.

    Args:
        page: The athlete's browser tab.
        minutes: The duration.
        effort: The effort.
    """
    _save(page, page.get_by_role("form", name="Add a water-polo session"), minutes, effort)


@when(
    parsers.parse(
        "the athlete adds a {minutes:d}-minute water-polo practice with an effort of {effort:d}"
        " for {day} from the activities table"
    )
)
def adds_from_table(
    page: Page, app_view: str, mistral: SimulatedMistral, minutes: int, effort: int, day: str
) -> None:
    """Add a practice from the form, with its day, duration and effort.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        mistral: The simulated model, which no step of the scenario may call.
        minutes: Its duration.
        effort: Its effort.
        day: The day named.
    """
    opens_form(page, app_view, mistral, "practice", day)
    fills_form(page, minutes, effort)


@then(
    parsers.parse(
        "the activities table lists {day}'s water-polo {kind}, reported by the athlete,"
        " {minutes:d} minutes, with an effort of {effort:d} rated by the athlete"
    )
)
def listed_rated(page: Page, day: str, kind: str, minutes: int, effort: int) -> None:
    """The row says the session, reported, its duration and the effort rated.

    Args:
        page: The athlete's browser tab.
        day: The day named.
        kind: Practice or match.
        minutes: Its duration.
        effort: Its effort.
    """
    expect(_rows(page, kind)).to_contain_text([f"reported{minutes} min"])
    expect(_badge(page, kind, day)).to_have_accessible_name(
        re.compile(rf": \w+ {effort} of 10, rated by you, counts\.")
    )


@then(
    parsers.parse(
        "the activities table lists {day}'s water-polo {kind}, reported by the athlete,"
        " {minutes:d} minutes, with an effort of {effort:d} taken from the verbal level"
    )
)
def listed_told(page: Page, app_view: str, day: str, kind: str, minutes: int, effort: int) -> None:
    """The row says the session, reported, its duration and the effort its level gives.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        day: The day named.
        kind: Practice or match.
        minutes: Its duration.
        effort: The effort of the level said.
    """
    _open(page, app_view)
    expect(_rows(page, kind)).to_contain_text([f"reported{minutes} min"])
    expect(_badge(page, kind, day)).to_have_accessible_name(
        re.compile(rf": \w+ {effort} of 10, told by you, counts\.")
    )


@when(
    parsers.parse(
        "the athlete changes its duration to {minutes:d} minutes and its effort to {effort:d}"
        " from its row"
    )
)
def corrects(
    page: Page, app_view: str, mistral: SimulatedMistral, minutes: int, effort: int
) -> None:
    """Open the only water-polo row's editor and save a new duration and effort.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        mistral: The simulated model, which no step of the scenario may call.
        minutes: The new duration.
        effort: The new effort.
    """
    _open(page, app_view)
    _table(page).get_by_role("button", name=re.compile(r"^Water-polo.*Correct it$")).click()
    _save(page, _table(page), minutes, effort)


@then(
    parsers.parse(
        "the activities table lists {day}'s water-polo {kind} once, {minutes:d} minutes,"
        " with an effort of {effort:d}"
    )
)
def listed_once_corrected(page: Page, day: str, kind: str, minutes: int, effort: int) -> None:
    """One row of that kind, with the corrected duration and effort.

    Args:
        page: The athlete's browser tab.
        day: The day named.
        kind: Practice or match.
        minutes: The duration.
        effort: The effort.
    """
    expect(_rows(page, kind)).to_have_count(1)
    expect(_rows(page, kind)).to_contain_text([f"{minutes} min"])
    expect(_badge(page, kind, day)).to_have_accessible_name(
        re.compile(rf": \w+ {effort} of 10, rated by you, counts\.")
    )


@when(parsers.parse("the athlete removes {day}'s water-polo {kind} from the activities table"))
def removes(page: Page, app_view: str, mistral: SimulatedMistral, day: str, kind: str) -> None:
    """Tap the row's trash button and wait for Undo.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        mistral: The simulated model, which no step of the scenario may call.
        day: The day named.
        kind: Practice or match.
    """
    _open(page, app_view)
    name = re.compile(rf"^Remove Water-polo {kind}, {day} ")
    page.get_by_role("button", name=name).click()
    expect(page.get_by_role("button", name="Undo")).to_be_visible()


@then(parsers.parse("the {kind} is no longer listed and no longer counts in the load"))
def gone(page: Page, product: Product, kind: str) -> None:
    """No row of that kind, and no water-polo session in the load.

    Args:
        page: The athlete's browser tab.
        product: The product's API.
        kind: Practice or match.
    """
    expect(_rows(page, kind)).to_have_count(0)
    sessions = [s for s in product.get(LOAD)["sessions"] if s["sport"] == Sport.WATER_POLO]
    assert sessions == []


@then(
    parsers.parse(
        "the activities table lists {day}'s water-polo {kind} again, {minutes:d} minutes,"
        " with an effort of {effort:d}"
    )
)
def listed_again(page: Page, day: str, kind: str, minutes: int, effort: int) -> None:
    """The row is back with its duration and effort.

    Args:
        page: The athlete's browser tab.
        day: The day named.
        kind: Practice or match.
        minutes: Its duration.
        effort: Its effort.
    """
    listed_once_corrected(page, day, kind, minutes, effort)


@then(
    parsers.parse(
        "the activities table lists {first}'s water-polo match and {second}'s water-polo practice"
    )
)
def both_listed(page: Page, first: str, second: str) -> None:
    """The match told in the chat and the practice added each have their row.

    Args:
        page: The athlete's browser tab.
        first: The match's day.
        second: The practice's day.
    """
    expect(_badge(page, "match", first)).to_have_count(1)
    expect(_badge(page, "practice", second)).to_have_count(1)


@then(parsers.parse("both count in the load, with a systemic load of {first:d} and {second:d}"))
def both_count(product: Product, first: int, second: int) -> None:
    """The load counts two water-polo sessions, with those systemic loads.

    Args:
        product: The product's API.
        first: One systemic load.
        second: The other.
    """
    sessions = [s for s in product.get(LOAD)["sessions"] if s["sport"] == Sport.WATER_POLO]
    assert sorted(s["systemic_load"] for s in sessions) == sorted([first, second])


@when(
    parsers.parse(
        "the athlete saves it with a duration of {minutes:d} minutes and an effort of {effort:d}"
    )
)
def saves_long(page: Page, minutes: int, effort: int) -> None:
    """Type the duration, tap the effort and tap Save once.

    Args:
        page: The athlete's browser tab.
        minutes: The duration.
        effort: The effort.
    """
    _tap_save(page.get_by_role("form", name="Add a water-polo session"), minutes, effort)


@then(
    parsers.parse(
        "the form asks to confirm the {minutes:d}-minute duration, and nothing is recorded"
    )
)
def asks_to_confirm(page: Page, load_dir: Path, minutes: int) -> None:
    """The form asks about that duration, and no fact was kept.

    Args:
        page: The athlete's browser tab.
        load_dir: Data directory.
        minutes: The duration asked about.
    """
    form = page.get_by_role("form", name="Add a water-polo session")
    expect(form.get_by_role("group", name="Confirm the duration")).to_contain_text(
        f"{minutes} min is a long water-polo session"
    )
    assert LocalJournal(load_dir, write_lock()).facts() == []


@then("Save is held until the athlete confirms the duration or changes it")
def save_held(page: Page) -> None:
    """Save is disabled while the question is shown, and the question has the focus.

    Args:
        page: The athlete's browser tab.
    """
    form = page.get_by_role("form", name="Add a water-polo session")
    expect(form.get_by_role("button", name="Save", exact=True)).to_be_disabled()
    expect(form.get_by_role("group", name="Confirm the duration")).to_be_focused()


@when("the athlete confirms the duration")
def confirms(page: Page) -> None:
    """Tap Save anyway and wait until the session is said saved.

    Args:
        page: The athlete's browser tab.
    """
    page.get_by_role("button", name="Save anyway").click()
    saved = page.get_by_role("status").filter(has_text=re.compile(r"^Saved Water-polo"))
    expect(saved).to_be_visible(timeout=SAVED_TIMEOUT_MS)
