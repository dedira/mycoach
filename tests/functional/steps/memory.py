"""Steps of `acceptance/memory.feature`.

The product is driven through the `mycoach-say`, `mycoach-facts` and `mycoach-memory`
commands. The message steps and their recorded model answers come from the understanding
steps, which also give the invented athlete a constraints file.
"""

import datetime as dt
import json
import os
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then, when

from mycoach.application.settings import CONSTRAINTS_ENV
from mycoach.cli import memory
from mycoach.cli.facts import Action, main
from mycoach.cli.settings import EXIT_OK
from mycoach.facts import SessionFact, Sport
from mycoach.journal import LocalJournal
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import constraints_document
from tests.fixtures.say_run import SayRun

BUILT_SCENARIOS = frozenset({"AC-500", "AC-501", "AC-503"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

FACT_LINE_INDENT = "  "
"""Start of each fact line in the list, under its message line."""

LISTED_DAY_FORMAT = "%A %Y-%m-%d"
"""How the list shows a day, such as "Wednesday 2026-11-25"."""

SCENARIO_DAY_FORMAT = "%A %d %B %Y"
"""How scenarios write a day, such as "Wednesday 25 November 2026"."""


def _run(capsys: pytest.CaptureFixture[str], arguments: list[str]) -> str:
    """Run the facts command and check it succeeds.

    Args:
        capsys: Pytest helper capturing the output.
        arguments: Command line arguments.

    Returns:
        What it printed.
    """
    assert main(arguments) == EXIT_OK
    return capsys.readouterr().out


def _fact_lines(output: str) -> list[str]:
    """Keep the fact lines of a list, without their indent.

    Args:
        output: What the list action printed.

    Returns:
        One line per fact, starting with its reference.
    """
    return [
        line.removeprefix(FACT_LINE_INDENT)
        for line in output.splitlines()
        if line.startswith(FACT_LINE_INDENT)
    ]


@when(parsers.parse("the athlete removes the {sport} session the coach recorded from it"))
def remove_session(coach_dir: Path, capsys: pytest.CaptureFixture[str], sport: str) -> None:
    """List the facts, find the session of that sport, and remove it by its reference.

    Args:
        coach_dir: Data directory of the product.
        capsys: Pytest helper capturing the output.
        sport: Sport as the scenario writes it, such as "water-polo".
    """
    capsys.readouterr()
    shown_sport = Sport(sport.replace("-", "_"))
    lines = [
        line for line in _fact_lines(_run(capsys, [Action.LIST])) if f": {shown_sport}," in line
    ]
    assert len(lines) == 1
    reference, _, _ = lines[0].partition(" ")
    _run(capsys, [Action.REMOVE, reference])


@then(parsers.parse("the coach lists only the {first} and {second} sessions of {day}"))
def listed_sessions(capsys: pytest.CaptureFixture[str], first: str, second: str, day: str) -> None:
    """The list shows exactly the two sessions left, each on that day.

    Args:
        capsys: Pytest helper capturing the output.
        first: Sport of one session.
        second: Sport of the other session.
        day: Their day, as the scenario writes it.
    """
    listed_day = f"{datetime.strptime(day, SCENARIO_DAY_FORMAT):{LISTED_DAY_FORMAT}}"
    lines = _fact_lines(_run(capsys, [Action.LIST]))
    for sport in (first, second):
        (line,) = [line for line in lines if f": {Sport(sport)}," in line]
        assert listed_day in line
    assert len(lines) == len((first, second))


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

PROPOSAL_REFERENCE = re.compile(r"accept (?P<reference>\w+)\)")
"""The reference the coach gives with a proposal, in its accept hint."""

NEXT_WEEK_HEADING = "Fixed commitments of the week of"
"""Heading of next week's commitments in the memory view."""


def _constraints_file() -> Path:
    """Locate the invented athlete's constraints file.

    Returns:
        Its path.
    """
    return Path(os.environ[CONSTRAINTS_ENV])


def _memory(capsys: pytest.CaptureFixture[str], arguments: list[str]) -> str:
    """Run the memory command and check it succeeds.

    Args:
        capsys: Pytest helper capturing the output.
        arguments: Command line arguments.

    Returns:
        What it printed.
    """
    capsys.readouterr()
    assert memory.main(arguments) == EXIT_OK
    return capsys.readouterr().out


@then(parsers.parse('the coach proposes to remember the preference "{preference}"'))
def preference_proposed(say_run: SayRun, preference: str) -> None:
    """The coach's answer shows the preference as waiting for the athlete.

    Args:
        say_run: Run of the scenario.
        preference: The preference, as the scenario writes it.
    """
    assert say_run.exit_code == EXIT_OK
    assert f"To remember, once you accept: preference: {preference.lower()}" in say_run.output


@then("nothing is stored without being visible to the athlete")
def not_stored_yet(capsys: pytest.CaptureFixture[str]) -> None:
    """The constraints file is unchanged, and the proposal waits in the memory view.

    Args:
        capsys: Pytest helper capturing the output.
    """
    stored = json.loads(_constraints_file().read_text(encoding="utf-8"))
    assert stored == constraints_document()
    shown = _memory(capsys, ["show"]).split("Waiting for your decision:", 1)[1]
    assert "preference: long run on saturday" in shown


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
def accept_change(say_run: SayRun, capsys: pytest.CaptureFixture[str]) -> None:
    """Accept the proposal by the reference the coach gave.

    Args:
        say_run: Run of the scenario, with the coach's answer.
        capsys: Pytest helper capturing the output.
    """
    (reference,) = PROPOSAL_REFERENCE.findall(say_run.output)
    assert _memory(capsys, ["accept", reference]).startswith("Remembered:")


@then(parsers.parse('the memory contains "water-polo on {first} and {second}"'))
def memory_shows_practice(capsys: pytest.CaptureFixture[str], first: str, second: str) -> None:
    """The memory view shows the practice on the new weekdays.

    Args:
        capsys: Pytest helper capturing the output.
        first: First weekday.
        second: Second weekday.
    """
    shown = _memory(capsys, ["show"])
    assert f"water_polo): {first.lower()}, {second.lower()}" in shown


@then("the next plan uses the corrected days")
def next_plan_corrected(capsys: pytest.CaptureFixture[str]) -> None:
    """Next week's fixed commitments, as the planner places them, are on the new days.

    Args:
        capsys: Pytest helper capturing the output.
    """
    shown = _memory(capsys, ["show"]).split(NEXT_WEEK_HEADING, 1)[1]
    days = [line.split(":")[0].strip() for line in shown.splitlines()[1:] if line.strip()]
    assert days == ["Tuesday", "Thursday"]
