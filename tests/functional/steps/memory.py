"""Steps of `acceptance/memory.feature`.

The product is driven through its API: messages go to `/messages`, the recorded facts
are read from `/facts` and removed through `/facts/removals`, the memory is read from
`/memory` and a proposal accepted through its route. The message steps and their recorded
model answers come from the understanding steps, which also give the invented athlete a
constraints file.
"""

import datetime as dt
import json
import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from pytest_bdd import given, parsers, then, when

from mycoach.application.settings import CONSTRAINTS_ENV
from mycoach.facts import FactKind, SessionFact, Sport
from mycoach.journal import LocalJournal
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import constraints_document
from tests.fixtures.say_run import SayRun
from tests.functional.product import ACCEPT_PROPOSAL, FACT_REMOVALS, FACTS, MEMORY, Product

BUILT_SCENARIOS = frozenset({"AC-500", "AC-501", "AC-503"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

SCENARIO_DAY_FORMAT = "%A %d %B %Y"
"""How scenarios write a day, such as "Wednesday 25 November 2026"."""


def _sessions(product: Product) -> list[dict[str, Any]]:
    """List the sessions the coach recorded, as the API lists them.

    Args:
        product: The product's API.

    Returns:
        Each session with its place in the journal, as the list of facts gives it.
    """
    listed: list[dict[str, Any]] = product.get(FACTS)["facts"]
    return [item for item in listed if item["fact"]["kind"] == FactKind.SESSION]


@when(parsers.parse("the athlete removes the {sport} session the coach recorded from it"))
def remove_session(coach_dir: Path, product: Product, sport: str) -> None:
    """List the facts, find the session of that sport, and remove it as it was listed.

    Args:
        coach_dir: Data directory of the product.
        product: The product's API.
        sport: Sport as the scenario writes it, such as "water-polo".
    """
    shown_sport = Sport(sport.replace("-", "_"))
    (listed,) = [item for item in _sessions(product) if item["fact"]["sport"] == shown_sport]
    removal = {"facts": [{"index": listed["index"], "fact": listed["fact"]}]}
    product.post(FACT_REMOVALS, removal)


@then(parsers.parse("the coach lists only the {first} and {second} sessions of {day}"))
def listed_sessions(product: Product, first: str, second: str, day: str) -> None:
    """The list holds exactly the two sessions left, each on that day.

    Args:
        product: The product's API.
        first: Sport of one session.
        second: Sport of the other session.
        day: Their day, as the scenario writes it.
    """
    listed_day = f"{datetime.strptime(day, SCENARIO_DAY_FORMAT):%Y-%m-%d}"
    assert len(product.get(FACTS)["facts"]) == len(_sessions(product))
    sessions = [item["fact"] for item in _sessions(product)]
    assert sorted(session["sport"] for session in sessions) == sorted((first, second))
    assert {session["day"] for session in sessions} == {listed_day}


@then("the removed session is kept apart, so the athlete can find it again")
def removed_kept(coach_dir: Path) -> None:
    """The removed session is in the file of removed facts.

    Args:
        coach_dir: Data directory of the product.
    """
    removed = [item.fact for item in LocalJournal(coach_dir, WriteLock(coach_dir)).removed_facts()]
    assert len(removed) == 1
    assert isinstance(removed[0], SessionFact)
    assert removed[0].sport is Sport.WATER_POLO


MEMORY_DAY = dt.date(2026, 11, 26)
"""Day the memory is corrected: its next week holds no match of the invented athlete."""

PREFERENCE_DESCRIPTION = "preference: {preference}"
"""How the coach describes a preference it proposes to remember."""


def _constraints_file() -> Path:
    """Locate the invented athlete's constraints file.

    Returns:
        Its path.
    """
    return Path(os.environ[CONSTRAINTS_ENV])


@then(parsers.parse('the coach proposes to remember the preference "{preference}"'))
def preference_proposed(say_run: SayRun, preference: str) -> None:
    """The coach's answer shows the preference as waiting for the athlete.

    Args:
        say_run: Run of the scenario.
        preference: The preference, as the scenario writes it.
    """
    proposals = [outcome["proposal"] for outcome in say_run.understood()["proposals"]]
    descriptions = [proposal["description"] for proposal in proposals if proposal is not None]
    assert PREFERENCE_DESCRIPTION.format(preference=preference.lower()) in descriptions


@then("nothing is stored without being visible to the athlete")
def not_stored_yet(product: Product) -> None:
    """The constraints file is unchanged, and the proposal waits in the memory.

    Args:
        product: The product's API.
    """
    stored = json.loads(_constraints_file().read_text(encoding="utf-8"))
    assert stored == constraints_document()
    pending = [proposal["description"] for proposal in product.get(MEMORY)["pending"]]
    assert PREFERENCE_DESCRIPTION.format(preference="long run on saturday") in pending


@given(parsers.parse('the memory contains "water-polo on {first} and {second}"'))
def memory_with_practice(
    coach_dir: Path, freeze_day: Callable[[dt.date], None], first: str, second: str
) -> None:
    """Write the invented athlete's practice on the given weekdays, on a day without match.

    Args:
        coach_dir: Data directory of the product, set with the constraints file.
        freeze_day: Freezes the clock.
        first: First weekday.
        second: Second weekday.
    """
    freeze_day(MEMORY_DAY)
    document = constraints_document()
    document["weekly_commitments"][0]["weekdays"] = [first.lower(), second.lower()]
    _constraints_file().write_text(json.dumps(document), encoding="utf-8")


@when("the athlete accepts the change the coach proposed")
def accept_change(say_run: SayRun, product: Product) -> None:
    """Accept the proposal the coach gave with its answer.

    Args:
        say_run: Run of the scenario, with the coach's answer.
        product: The product's API.
    """
    (outcome,) = say_run.understood()["proposals"]
    product.post(ACCEPT_PROPOSAL.format(proposal_id=outcome["proposal"]["proposal_id"]))


@then(parsers.parse('the memory contains "water-polo on {first} and {second}"'))
def memory_shows_practice(product: Product, first: str, second: str) -> None:
    """The memory holds the practice on the new weekdays.

    Args:
        product: The product's API.
        first: First weekday.
        second: Second weekday.
    """
    commitments = product.get(MEMORY)["constraints"]["weekly_commitments"]
    practices = [item for item in commitments if item["sport"] == Sport.WATER_POLO]
    assert [practice["weekdays"] for practice in practices] == [[first.lower(), second.lower()]]


@then("the next plan uses the corrected days")
def next_plan_corrected(product: Product) -> None:
    """Next week's fixed commitments, as the planner places them, are on the new days.

    Args:
        product: The product's API.
    """
    commitments = product.get(MEMORY)["next_week_commitments"]
    days = [dt.date.fromisoformat(commitment["day"]) for commitment in commitments]
    assert [f"{day:%A}" for day in days] == ["Tuesday", "Thursday"]
