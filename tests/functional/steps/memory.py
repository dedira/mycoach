"""Steps of `acceptance/memory.feature`.

The product is driven through the `mycoach-say` and `mycoach-facts` commands. The
message steps and their recorded model answers come from the understanding steps.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest
from pytest_bdd import parsers, then, when

from mycoach.cli.facts import Action, main
from mycoach.cli.settings import EXIT_OK
from mycoach.facts import SessionFact, Sport
from mycoach.journal import LocalJournal

BUILT_SCENARIOS = frozenset({"AC-503"})
"""Scenarios of the feature whose behaviour is fully built and verified here."""

FACT_LINE_INDENT = "  "
"""Start of each fact line in the list, under its message line."""

LISTED_DAY_FORMAT = "%A %Y-%m-%d"
"""How the list shows a day, such as "Wednesday 2026-11-25"."""

SCENARIO_DAY_FORMAT = "%A %d %B %Y"
"""How scenarios write a day, such as "Wednesday 25 November 2026"."""


@dataclass
class FactsRun:
    """What the facts command printed in the scenario.

    Attributes:
        outputs: Standard output of each run, in order.
    """

    outputs: list[str] = field(default_factory=list)


@pytest.fixture
def facts_run() -> FactsRun:
    """Share the runs of the facts command between the steps of a scenario.

    Returns:
        An empty record.
    """
    return FactsRun()


def _run(facts_run: FactsRun, capsys: pytest.CaptureFixture[str], arguments: list[str]) -> str:
    """Run the facts command, check it succeeds, and keep its output.

    Args:
        facts_run: Runs of the scenario.
        capsys: Pytest helper capturing the output.
        arguments: Command line arguments.

    Returns:
        What it printed.
    """
    assert main(arguments) == EXIT_OK
    output = capsys.readouterr().out
    facts_run.outputs.append(output)
    return output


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
def remove_session(
    coach_dir: Path, facts_run: FactsRun, capsys: pytest.CaptureFixture[str], sport: str
) -> None:
    """List the facts, find the session of that sport, and remove it by its reference.

    Args:
        coach_dir: Data directory of the product.
        facts_run: Runs of the scenario.
        capsys: Pytest helper capturing the output.
        sport: Sport as the scenario writes it, such as "water-polo".
    """
    capsys.readouterr()
    shown_sport = Sport(sport.replace("-", "_"))
    lines = [
        line
        for line in _fact_lines(_run(facts_run, capsys, [Action.LIST]))
        if f": {shown_sport}," in line
    ]
    assert len(lines) == 1
    reference, _, _ = lines[0].partition(" ")
    _run(facts_run, capsys, [Action.REMOVE, reference])


@then(parsers.parse("the coach lists only the {first} and {second} sessions of {day}"))
def listed_sessions(
    facts_run: FactsRun, capsys: pytest.CaptureFixture[str], first: str, second: str, day: str
) -> None:
    """The list shows exactly the two sessions left, each on that day.

    Args:
        facts_run: Runs of the scenario.
        capsys: Pytest helper capturing the output.
        first: Sport of one session.
        second: Sport of the other session.
        day: Their day, as the scenario writes it.
    """
    listed_day = f"{datetime.strptime(day, SCENARIO_DAY_FORMAT):{LISTED_DAY_FORMAT}}"
    lines = _fact_lines(_run(facts_run, capsys, [Action.LIST]))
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
    removed = [item.fact for item in LocalJournal(coach_dir).removed_facts()]
    assert len(removed) == 1
    assert isinstance(removed[0], SessionFact)
    assert removed[0].sport is Sport.WATER_POLO
