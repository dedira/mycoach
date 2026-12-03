"""Steps of `acceptance/daily-loop.feature` about the water-polo sessions of the table.

The sessions are sent to the API as the activities table sends them: a form refused, or
the same form sent twice, as a double tap or a retry does. The model is replaced at its
real address, to show that no request reaches it.
"""

import datetime as dt
import uuid
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import parsers, then, when

from mycoach.api.app import API_PREFIX
from mycoach.api.errors import ErrorKind
from mycoach.application.settings import write_lock
from mycoach.facts import Sport, WaterPoloKind
from mycoach.journal import LocalJournal
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.product import LOAD, Product

BUILT_SCENARIOS = frozenset({"AC-326", "AC-331"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

SESSIONS = "/water-polo/sessions"
"""Route adding a water-polo session."""

ACTIVITIES = "/activities"
"""Route of the activities table, with the water-polo sessions of its page."""

TODAY = dt.date(2030, 1, 11)
"""Today in the scenarios: a Friday."""

DAYS = {
    "Tuesday": dt.date(2030, 1, 8),
    "Thursday": dt.date(2030, 1, 10),
    "tomorrow": TODAY + dt.timedelta(days=1),
}
"""The days the scenarios name, as they fall in the week of `TODAY`."""

REFUSED_FIELDS = {"duration": "duration_minutes", "missing effort": "effort"}
"""The field a refusal names, for each reason a scenario gives."""


@pytest.fixture
def answers() -> list[dict[str, Any]]:
    """Keep the answers the API gave to the sessions sent in a scenario.

    Returns:
        An empty list, filled by the steps, each answer with its status and body.
    """
    return []


def _practice(day: str, minutes: int, effort: int | None) -> dict[str, Any]:
    """Write a water-polo practice as the form sends it.

    Args:
        day: The day, as the scenario names it.
        minutes: Its duration.
        effort: Its effort, None when the athlete gave none.

    Returns:
        The body.
    """
    body: dict[str, Any] = {
        "session_id": str(uuid.uuid4()),
        "day": DAYS[day].isoformat(),
        "water_polo_kind": WaterPoloKind.PRACTICE,
        "duration_minutes": minutes,
    }
    if effort is not None:
        body["effort"] = effort
    return body


def _send(product: Product, body: dict[str, Any], answers: list[dict[str, Any]]) -> None:
    """Send a session and keep the answer, whatever its status.

    Args:
        product: The product's API.
        body: The session.
        answers: Where the answer is kept.
    """
    answer = product.client.post(f"{API_PREFIX}{SESSIONS}", json=body)
    answers.append({"status": answer.status_code, "body": answer.json()})


@when(
    parsers.parse(
        "the athlete adds a water-polo practice for {day} with a duration of {minutes:d} minutes"
        " and an effort of {effort:d}"
    )
)
def adds_practice(
    load_dir: Path,
    freeze_day: Callable[[dt.date], None],
    product: Product,
    answers: list[dict[str, Any]],
    day: str,
    minutes: int,
    effort: int,
) -> None:
    """Send a practice with its duration and effort, today being Friday.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        freeze_day: Freezes the clock.
        product: The product's API.
        answers: Where the answer is kept.
        day: The day named.
        minutes: Its duration.
        effort: Its effort.
    """
    freeze_day(TODAY)
    _send(product, _practice(day, minutes, effort), answers)


@when(
    parsers.parse(
        "the athlete adds a water-polo practice for {day} with a duration of {minutes:d} minutes"
        " and no effort"
    )
)
def adds_practice_without_effort(
    load_dir: Path,
    freeze_day: Callable[[dt.date], None],
    product: Product,
    answers: list[dict[str, Any]],
    day: str,
    minutes: int,
) -> None:
    """Send a practice with its duration only, today being Friday.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        freeze_day: Freezes the clock.
        product: The product's API.
        answers: Where the answer is kept.
        day: The day named.
        minutes: Its duration.
    """
    freeze_day(TODAY)
    _send(product, _practice(day, minutes, None), answers)


@then(parsers.parse("the session is refused for its {reason}, and nothing is recorded"))
def refused(load_dir: Path, answers: list[dict[str, Any]], reason: str) -> None:
    """The latest session sent was refused as invalid, naming why, and no fact was kept.

    Args:
        load_dir: Data directory.
        answers: The answers kept.
        reason: Why the scenario says it is refused.
    """
    latest = answers[-1]
    assert latest["status"] == HTTPStatus.UNPROCESSABLE_ENTITY, latest
    assert latest["body"]["kind"] == ErrorKind.INVALID
    named = REFUSED_FIELDS.get(reason, "after today")
    assert named in latest["body"]["detail"], latest
    assert LocalJournal(load_dir, write_lock()).facts() == []


@when(
    parsers.parse(
        "the same {minutes:d}-minute water-polo practice with an effort of {effort:d}"
        " for {day} is sent twice"
    )
)
def sent_twice(
    load_dir: Path,
    freeze_day: Callable[[dt.date], None],
    product: Product,
    answers: list[dict[str, Any]],
    minutes: int,
    effort: int,
    day: str,
) -> None:
    """Send one practice twice under its identifier, today being Friday.

    Args:
        load_dir: Data directory, with the rules of the load steps.
        freeze_day: Freezes the clock.
        product: The product's API.
        answers: Where the answers are kept.
        minutes: Its duration.
        effort: Its effort.
        day: The day named.
    """
    freeze_day(TODAY)
    body = _practice(day, minutes, effort)
    _send(product, body, answers)
    _send(product, body, answers)
    assert [a["status"] for a in answers] == [HTTPStatus.OK, HTTPStatus.OK]
    assert [a["body"]["recorded"] for a in answers] == [True, False]


@then(parsers.parse("the activities table lists {day}'s water-polo practice once"))
def listed_once(product: Product, day: str) -> None:
    """The activities page lists one practice on that day.

    Args:
        product: The product's API.
        day: The day named.
    """
    listed = product.get(ACTIVITIES)["water_polo"]
    assert [(s["day"], s["water_polo_kind"]) for s in listed] == [
        (DAYS[day].isoformat(), WaterPoloKind.PRACTICE)
    ]


@then(
    parsers.parse(
        "the session counts in the load with a systemic load of {load:d}, without a call to a model"
    )
)
def counts_in_load(product: Product, mistral: SimulatedMistral, load: int) -> None:
    """The load counts one water-polo session with that systemic load; no model was asked.

    Args:
        product: The product's API.
        mistral: The simulated model.
        load: The systemic load expected.
    """
    sessions = [s for s in product.get(LOAD)["sessions"] if s["sport"] == Sport.WATER_POLO]
    assert [s["systemic_load"] for s in sessions] == [load]
    assert mistral.requests == 0
