"""Steps of `acceptance/daily-loop.feature`.

The product is driven through the `mycoach-open` command. Activities and reported
efforts come from the load steps, messages from the understanding steps.
"""

from dataclasses import dataclass
from pathlib import Path

import pytest
from pytest_bdd import parsers, then, when

from mycoach.cli.open import main
from mycoach.cli.settings import EXIT_OK
from mycoach.debrief import EFFORT_QUESTION
from mycoach.sources.garmin_personal_api import parse_activity
from tests.fixtures import load_garmin_payload
from tests.fixtures.recorded_week import RECORDED_WEEK, VIRTUAL_RIDE

BUILT_SCENARIOS = frozenset({"AC-306", "AC-307"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

ACTIVITY_INDENT = "  "
"""Start of each activity line of the debrief."""

NOTHING_DUE = "Nothing to debrief"
"""Start of the line saying no activity waits for an effort."""


@dataclass
class OpenRun:
    """What the open command printed.

    Attributes:
        output: Standard output.
    """

    output: str = ""


@pytest.fixture
def open_run() -> OpenRun:
    """Share the run of the open command between the steps of a scenario.

    Returns:
        An empty run.
    """
    return OpenRun()


@when("the athlete opens the coach")
def athlete_opens(load_dir: Path, open_run: OpenRun, capsys: pytest.CaptureFixture[str]) -> None:
    """Run the open command.

    Args:
        load_dir: Data directory, with the rules and profile of the load steps.
        open_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
    """
    capsys.readouterr()
    assert main([]) == EXIT_OK
    open_run.output = capsys.readouterr().out


@then("the coach lists the other activities of the last 7 days, newest day first")
def lists_unrated(open_run: OpenRun) -> None:
    """Every recorded activity but the rated ride is listed, newest first.

    Args:
        open_run: Run of the scenario.
    """
    unrated = [
        parse_activity(load_garmin_payload(name)) for name in RECORDED_WEEK if name != VIRTUAL_RIDE
    ]
    newest_first = sorted(unrated, key=lambda activity: activity.start_local, reverse=True)
    expected = [
        (f"{activity.start_local:%A %Y-%m-%d}, ", f"({activity.sport})")
        for activity in newest_first
    ]
    listed = [
        line.removeprefix(ACTIVITY_INDENT)
        for line in open_run.output.splitlines()
        if line.startswith(ACTIVITY_INDENT)
    ]
    assert len(listed) == len(expected)
    for line, (day, sport) in zip(listed, expected, strict=True):
        assert line.startswith(day)
        assert sport in line


@then("the coach asks for their perceived effort in a single question")
def single_question(open_run: OpenRun) -> None:
    """The debrief ends with one question, asked once.

    Args:
        open_run: Run of the scenario.
    """
    assert open_run.output.count("?") == 1
    assert open_run.output.splitlines()[-1].startswith(EFFORT_QUESTION)


@then(parsers.parse('the coach gives the example answer "{answer}"'))
def example_given(open_run: OpenRun, answer: str) -> None:
    """The question carries the example answer, quoted as the athlete can send it.

    Args:
        open_run: Run of the scenario.
        answer: The example the scenario expects, also sent by the next step.
    """
    assert open_run.output.splitlines()[-1].endswith(f'"{answer}"')


@then("the coach has nothing to debrief")
def nothing_due(open_run: OpenRun) -> None:
    """The coach lists no activity.

    Args:
        open_run: Run of the scenario.
    """
    assert open_run.output.startswith(NOTHING_DUE)
