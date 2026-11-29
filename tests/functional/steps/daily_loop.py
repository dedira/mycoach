"""Steps of `acceptance/daily-loop.feature`.

The product is driven through its API: opening the coach reads what is due today, as the
daily view does. Activities and reported efforts come from the load steps, messages from
the understanding steps.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import parsers, then, when

from mycoach.debrief import EFFORT_QUESTION
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import RECORDED_WEEK, VIRTUAL_RIDE
from tests.functional.product import TODAY, Product

BUILT_SCENARIOS = frozenset({"AC-306", "AC-307"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""


@dataclass
class OpenRun:
    """What is due today, as the coach last said it.

    Attributes:
        due: The answer of the route, once read.
    """

    due: dict[str, Any] | None = None

    def debrief(self) -> dict[str, Any]:
        """Return the debrief, once read.

        Returns:
            The activities waiting for an effort and the question asking it.
        """
        assert self.due is not None
        debrief: dict[str, Any] = self.due["debrief"]
        return debrief


@pytest.fixture
def open_run() -> OpenRun:
    """Share what is due between the steps of a scenario.

    Returns:
        An empty run.
    """
    return OpenRun()


@when("the athlete opens the coach")
def athlete_opens(load_dir: Path, open_run: OpenRun, product: Product) -> None:
    """Read what is due today.

    Args:
        load_dir: Data directory, with the rules and profile of the load steps.
        open_run: Run of the scenario.
        product: The product's API.
    """
    open_run.due = product.get(TODAY)


@then("the coach lists the other activities of the last 7 days, newest day first")
def lists_unrated(open_run: OpenRun) -> None:
    """Every recorded activity but the rated ride waits for an effort, newest first.

    Args:
        open_run: Run of the scenario.
    """
    unrated = [
        parse_activity(load_garmin_payload(name)) for name in RECORDED_WEEK if name != VIRTUAL_RIDE
    ]
    newest_first = sorted(unrated, key=lambda activity: activity.start_local, reverse=True)
    expected = [(f"{activity.start_local:%Y-%m-%d}", activity.sport) for activity in newest_first]
    debrief = open_run.debrief()
    every = debrief["to_ask"] + debrief["cannot_reach"]
    waiting = sorted(every, key=lambda session: session["day"], reverse=True)
    assert [(session["day"], session["sport"]) for session in waiting] == expected
    for listed in (debrief["to_ask"], debrief["cannot_reach"]):
        days = [session["day"] for session in listed]
        assert days == sorted(days, reverse=True)


@then("the coach asks for their perceived effort in a single question")
def single_question(open_run: OpenRun) -> None:
    """The debrief holds one question for every activity it lists.

    Args:
        open_run: Run of the scenario.
    """
    ask = open_run.debrief()["ask"]
    assert ask is not None
    assert ask["question"].startswith(EFFORT_QUESTION)


@then(parsers.parse('the coach gives the example answer "{answer}"'))
def example_given(open_run: OpenRun, answer: str) -> None:
    """The question carries the example answer, as the athlete can send it.

    Args:
        open_run: Run of the scenario.
        answer: The example the scenario expects, also sent by the next step.
    """
    assert open_run.debrief()["ask"]["example_answer"] == answer


@then("the coach has nothing to debrief")
def nothing_due(open_run: OpenRun, product: Product) -> None:
    """No activity waits for an effort or holds an estimate, and no question is asked.

    Args:
        open_run: Run of the scenario.
        product: The product's API.
    """
    open_run.due = product.get(TODAY)
    debrief = open_run.debrief()
    assert debrief["to_ask"] == []
    assert debrief["estimated"] == []
    assert debrief["cannot_reach"] == []
    assert debrief["ask"] is None
