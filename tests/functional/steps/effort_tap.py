"""Steps of `acceptance/daily-loop.feature` about an effort tapped in the activities table.

The athlete's browser opens the daily view served by the API and taps an effort, or the
same tap is sent twice to the API, as a double tap or a retry does. The model is
replaced at its real address, to show that no request reaches it.
"""

import re
import uuid
from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path

import httpx
import pytest
import respx
from playwright.sync_api import Page, Response, expect
from pytest_bdd import given, parsers, then, when

from mycoach.activities import SportFamily
from mycoach.api.app import API_PREFIX
from mycoach.api.errors import ErrorKind
from mycoach.application.fetching import API_KEY_ENV as GARMIN_KEY_ENV
from mycoach.application.settings import DEFAULT_WEB_DIR, WEB_DIR_ENV, write_lock
from mycoach.facts import SessionFact, SessionStatus
from mycoach.journal import LocalJournal
from mycoach.load import EffortSource
from mycoach.report_matching import FACT_SPORT_FAMILIES
from mycoach.sources.garmin_personal_api import ACTIVITY_SEARCH_PATH, TOKEN_PATH, parse_activity
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import VIRTUAL_RIDE, VIRTUAL_RIDE_DAY
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.daily_view import served_daily_view
from tests.functional.product import FACT_REMOVALS, FACTS, FETCHES, LOAD, Product

BUILT_SCENARIOS = frozenset({"AC-308", "AC-309", "AC-310", "AC-311", "AC-312", "AC-313", "AC-314"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

EFFORTS = "/efforts"
"""Route recording an effort tapped on a recorded activity."""

SCALE = range(1, 11)
"""Efforts the scale of an activity offers."""

RIDE_ID = parse_activity(load_garmin_payload(VIRTUAL_RIDE)).source_id
"""Identifier of the recorded indoor ride, as the app lists it."""

RIDE_BADGE = re.compile(r"^.*, Friday,? .*: .*(Rate|Change) it$")
"""Accessible name of the ride's effort badge in the activities table."""

UNDO_ENDINGS = ("/restore", "/water-polo/restores")
"""Ends of the addresses an Undo of the activities table posts to."""

SAVED_TIMEOUT_MS = 10_000
"""Longest wait for the daily view to say a tapped effort is saved."""


@pytest.fixture
def app_view(load_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve the daily view over the data the load steps stored.

    Args:
        load_dir: Data directory, with the rules and profile of the load steps.
        monkeypatch: Pytest helper to change the environment.

    Yields:
        The address of the daily view, served from the app `mise run test:functional`
        just built.
    """
    monkeypatch.setenv(WEB_DIR_ENV, str(DEFAULT_WEB_DIR.resolve()))
    with served_daily_view() as address:
        yield address


@when("the athlete opens the app")
def opens_app(page: Page, app_view: str, mistral: SimulatedMistral) -> None:
    """Open the daily view in the athlete's browser.

    Args:
        page: The athlete's browser tab.
        app_view: Address of the daily view.
        mistral: The simulated model, which no step of the scenario may call.
    """
    page.goto(app_view)


@then("the ride's effort in the activities table opens the efforts from 1 to 10")
def offers_scale(page: Page) -> None:
    """Tapping the ride's effort shows the ten efforts of the scale.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    table.get_by_role("button", name=RIDE_BADGE).click()
    for effort in SCALE:
        expect(table.get_by_role("button", name=f"Effort {effort} of 10,")).to_be_visible()


@when(parsers.parse("the athlete taps {effort:d} for Friday's indoor ride"))
def taps(page: Page, effort: int) -> None:
    """Tap an effort on the ride and wait until the view says it is saved.

    Args:
        page: The athlete's browser tab.
        effort: The effort tapped.
    """
    table = page.get_by_role("table", name="Activities")
    scale = table.get_by_role("button", name=f"Effort {effort} of 10,")
    if not scale.is_visible():
        table.get_by_role("button", name=RIDE_BADGE).click()
    scale.click()
    saved = page.get_by_role("status").filter(has_text=f": {effort}/10")
    expect(saved).to_contain_text("Saved for", timeout=SAVED_TIMEOUT_MS)


@when(parsers.parse("the same tap of {effort:d} for Friday's indoor ride is sent twice"))
def taps_twice(product: Product, mistral: SimulatedMistral, effort: int) -> None:
    """Send one tap twice to the API, as a double tap or a retry after a lost answer.

    Args:
        product: The product's API.
        mistral: The simulated model, which no step of the scenario may call.
        effort: The effort tapped.
    """
    tap = {"tap_id": str(uuid.uuid4()), "activity_id": RIDE_ID, "effort": effort}
    first = product.post(EFFORTS, tap)
    again = product.post(EFFORTS, tap)
    assert first["recorded"] is True
    assert again["recorded"] is False
    assert again["fact"] == first["fact"]


@then(parsers.parse("the ride is recorded with an effort of {effort:d}, without a call to a model"))
def recorded(load_dir: Path, mistral: SimulatedMistral, effort: int) -> None:
    """The journal holds one reported cycling session of the ride's day, and no message.

    Args:
        load_dir: Data directory.
        mistral: The simulated model.
        effort: The effort tapped.
    """
    journal = LocalJournal(load_dir, write_lock())
    facts = journal.facts()
    assert len(facts) == 1
    fact = facts[0]
    assert isinstance(fact, SessionFact)
    assert fact.status is SessionStatus.REPORTED
    assert fact.day == VIRTUAL_RIDE_DAY
    assert fact.sport is not None
    assert FACT_SPORT_FAMILIES[fact.sport] is SportFamily.CYCLING
    assert fact.effort == effort
    assert journal.messages() == []
    assert mistral.requests == 0


@pytest.fixture
def refusals() -> list[dict[str, object]]:
    """Keep the answers the API refused in a scenario.

    Returns:
        An empty list, filled by the steps.
    """
    return []


@when(
    parsers.parse(
        "the athlete taps {first:d} for Friday's indoor ride, then taps {second:d} on it again"
    )
)
def taps_then_again(product: Product, mistral: SimulatedMistral, first: int, second: int) -> None:
    """Rate the ride, then rate it again as a new tap; both are recorded.

    Args:
        product: The product's API.
        mistral: The simulated model, which no step of the scenario may call.
        first: The first effort tapped.
        second: The effort tapped again.
    """
    for effort in (first, second):
        tap = {"tap_id": str(uuid.uuid4()), "activity_id": RIDE_ID, "effort": effort}
        assert product.post(EFFORTS, tap)["recorded"] is True


@then(
    parsers.parse(
        "the ride's effort is {effort:d}, rated by the athlete, without a call to a model"
    )
)
def rated_again(product: Product, mistral: SimulatedMistral, effort: int) -> None:
    """The load counts the ride with the latest effort tapped, and no model was called.

    Args:
        product: The product's API.
        mistral: The simulated model.
        effort: The latest effort tapped.
    """
    ride = [s for s in product.get(LOAD)["sessions"] if s["activity_id"] == RIDE_ID]
    assert len(ride) == 1
    assert ride[0]["effort"] == effort
    assert ride[0]["effort_source"] == EffortSource.RATED
    assert mistral.requests == 0


@when(
    parsers.parse(
        "the athlete taps {effort:d} for Friday's indoor ride, removes that effort,"
        " then the same tap arrives again"
    )
)
def taps_removes_then_again(
    product: Product, refusals: list[dict[str, object]], effort: int
) -> None:
    """Rate the ride, remove the fact as the facts list shows it, then resend the tap.

    Args:
        product: The product's API.
        refusals: Answers the API refused.
        effort: The effort tapped.
    """
    tap = {"tap_id": str(uuid.uuid4()), "activity_id": RIDE_ID, "effort": effort}
    product.post(EFFORTS, tap)
    listed = product.get(FACTS)["facts"]
    product.post(
        FACT_REMOVALS,
        {"facts": [{"index": item["index"], "fact": item["fact"]} for item in listed]},
    )
    answer = product.client.post(f"{API_PREFIX}{EFFORTS}", json=tap)
    refusals.append({"status": answer.status_code, **answer.json()})


@then("the late tap is refused as removed, and no effort is recorded for the ride")
def late_tap_refused(load_dir: Path, refusals: list[dict[str, object]]) -> None:
    """The API answered a conflict, and the journal holds no fact.

    Args:
        load_dir: Data directory.
        refusals: Answers the API refused.
    """
    assert len(refusals) == 1
    assert refusals[0]["status"] == HTTPStatus.CONFLICT
    assert refusals[0]["kind"] == ErrorKind.CONFLICT
    assert LocalJournal(load_dir, write_lock()).facts() == []


@then(
    "the activities table shows Friday's indoor ride with a moderate effort estimated from its"
    " heart rate"
)
def shows_estimated(page: Page) -> None:
    """The ride's badge says the moderate band's middle, estimated from heart rate.

    Args:
        page: The athlete's browser tab.
    """
    table = page.get_by_role("table", name="Activities")
    badge = table.get_by_role("button", name=RIDE_BADGE)
    expect(badge).to_contain_text("Moderate 5")
    expect(badge).to_have_accessible_name(re.compile("estimated from heart rate"))
    badge.click()
    expect(table.get_by_role("button", name="Effort 7 of 10,")).to_be_enabled()


RIDE_REMOVE = re.compile(r"^Remove .*, Friday,? ")
"""Accessible name of the ride's trash button in the activities table."""

REMOVAL = f"/activities/{RIDE_ID}/removal"
"""Route that removes the ride."""

GARMIN_KEY = "removal-garmin-key"  # pragma: allowlist secret
"""Personal key of the activity platform set for a fetch."""

GARMIN_TOKEN = "removal-garmin-token"  # noqa: S105  # nosec B105
"""Token answered by the simulated token exchange."""


@when("the athlete removes Friday's indoor ride from the activities table")
def removes(page: Page) -> None:
    """Tap the ride's trash button and wait until the view offers to undo it.

    Args:
        page: The athlete's browser tab.
    """
    page.get_by_role("button", name=RIDE_REMOVE).click()
    expect(page.get_by_role("button", name="Undo")).to_be_visible()


@then("the ride is no longer listed, and no effort is recorded for it")
def no_longer_listed(page: Page, product: Product) -> None:
    """The table holds no ride, and no fact is listed.

    Args:
        page: The athlete's browser tab.
        product: The product's API.
    """
    expect(page.get_by_role("button", name=RIDE_REMOVE)).to_have_count(0)
    assert product.get(FACTS)["facts"] == []


@when("the athlete undoes the removal")
def undoes(page: Page) -> None:
    """Tap Undo, check the server brought the removal back, and wait until the line goes.

    Args:
        page: The athlete's browser tab.
    """
    with page.expect_response(_is_undo) as answer:
        page.get_by_role("button", name="Undo").click()
    assert answer.value.ok, answer.value.status
    expect(page.get_by_role("button", name="Undo")).to_have_count(0)


def _is_undo(response: Response) -> bool:
    """Tell whether an answer of the API is to an Undo of the activities table.

    Args:
        response: The answer.

    Returns:
        True for the answer to bringing back an activity or a water-polo session.
    """
    return response.request.method == "POST" and response.url.endswith(UNDO_ENDINGS)


@then("the activities table lists the ride again")
def listed_again(page: Page) -> None:
    """The ride's effort badge says the effort given to it.

    Args:
        page: The athlete's browser tab.
    """
    badge = page.get_by_role("table", name="Activities").get_by_role("button", name=RIDE_BADGE)
    expect(badge).to_contain_text("5")


@given("the athlete rated Friday's indoor ride 5, then removed it")
def rated_then_removed(product: Product) -> None:
    """Tap 5 on the ride, then remove it, through the routes the table calls.

    Args:
        product: The product's API.
    """
    product.post(EFFORTS, {"tap_id": str(uuid.uuid4()), "activity_id": RIDE_ID, "effort": 5})
    removed = product.post(REMOVAL)
    assert removed["removed_now"] is True
    assert [fact["effort"] for fact in removed["removed_facts"]] == [5]


@when("the athlete fetches Friday's activities again")
def fetches_again(
    product: Product, garmin: respx.MockRouter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fetch the ride's day from the simulated platform, which still holds the ride.

    Args:
        product: The product's API.
        garmin: Router replacing the activity platform.
        monkeypatch: Pytest helper to change the environment.
    """
    monkeypatch.setenv(GARMIN_KEY_ENV, GARMIN_KEY)
    payload = load_garmin_payload(VIRTUAL_RIDE)
    garmin.post(TOKEN_PATH).respond(HTTPStatus.OK, text=GARMIN_TOKEN)

    def search(request: httpx.Request) -> httpx.Response:
        """Answer the search with the ride on its first page only.

        Args:
            request: Search request.

        Returns:
            The page.
        """
        is_first_page = int(request.url.params["start"]) == 0
        return httpx.Response(HTTPStatus.OK, json=[payload] if is_first_page else [])

    garmin.get(ACTIVITY_SEARCH_PATH).mock(side_effect=search)
    day = f"{VIRTUAL_RIDE_DAY:%Y-%m-%d}"
    fetched = product.run_job(FETCHES, {"since": day, "until": day})
    assert fetched["status"] == "succeeded", fetched["failure"]


@then("the ride is listed again, its effort unknown")
def listed_without_effort(product: Product) -> None:
    """The activities list holds the ride, with no effort, and no fact is recorded.

    Args:
        product: The product's API.
    """
    [ride] = [a for a in product.get("/activities")["activities"] if a["activity_id"] == RIDE_ID]
    assert ride["effort"] is None
    assert product.get(FACTS)["facts"] == []
