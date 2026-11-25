"""Steps of the planning scenarios, driven through the `mycoach-plan` command.

The athlete's private files are replaced by invented ones in a temporary folder, with
the real coaching rules. The day is frozen on the Monday of the invented week.
"""

import datetime as dt
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then, when

from mycoach.cli.plan import main
from mycoach.cli.settings import DATA_DIR_ENV, EXIT_ERROR, RULES_DIR_ENV
from mycoach.cli.training import CONSTRAINTS_ENV, HEART_RATE_ENV
from mycoach.constraints import AthleteConstraints
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from tests.fixtures.planning import MONDAY, constraints_document, session, week

BUILT_SCENARIOS = frozenset({"AC-406"})
"""Scenarios fully built and verified here."""

RULES_DIR = Path(__file__).parents[3] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

STORED_AT = dt.datetime(2030, 1, 6, 18, tzinfo=dt.UTC)
"""When the invented plan is stored, the evening before its week."""

NOT_PASSING = "Does not pass the rules"
"""Words saying the shown plan breaks a rule."""


@dataclass
class PlanRun:
    """What the plan command answered.

    Attributes:
        exit_code: Exit code.
        output: Standard output.
    """

    exit_code: int | None = None
    output: str = ""


@pytest.fixture
def plan_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, freeze_day: Callable[[dt.date], None]
) -> Path:
    """Point the product at an empty data folder, invented constraints and the real rules.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.

    Returns:
        The data directory.
    """
    constraints = tmp_path / "constraints.json"
    constraints.write_text(json.dumps(constraints_document()), encoding="utf-8")
    data_dir = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))
    monkeypatch.setenv(RULES_DIR_ENV, str(RULES_DIR))
    monkeypatch.setenv(CONSTRAINTS_ENV, str(constraints))
    monkeypatch.setenv(HEART_RATE_ENV, str(tmp_path / "no_heart_rate.json"))
    freeze_day(MONDAY)
    return data_dir


@pytest.fixture
def plan_run() -> PlanRun:
    """Share the run of the plan command between the steps of a scenario.

    Returns:
        An empty run.
    """
    return PlanRun()


@given("the week's plan holds four hard sessions in seven days with the commitments")
def plan_over_the_cap(plan_dir: Path) -> None:
    """Store a week with the hard practice, the match and two hard runs.

    Args:
        plan_dir: Data directory.
    """
    constraints = AthleteConstraints.model_validate(constraints_document())
    plan = week(constraints, [session(0, zone=4), session(6, zone=3)])
    LocalPlanStore(plan_dir).add(plan, PlanAuthor.COACH, STORED_AT)


@when("the athlete shows the week's plan")
def show_plan(plan_dir: Path, plan_run: PlanRun, capsys: pytest.CaptureFixture[str]) -> None:
    """Run the plan command on the current week.

    Args:
        plan_dir: Data directory.
        plan_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
    """
    capsys.readouterr()
    plan_run.exit_code = main(["show"])
    plan_run.output = capsys.readouterr().out


@then(parsers.parse('the plan is shown as not passing the rules, naming "{rule}"'))
def shown_as_failing(plan_run: PlanRun, rule: str) -> None:
    """The command fails, shows the week and names the rule broken.

    Args:
        plan_run: Run of the scenario.
        rule: The rule the scenario expects.
    """
    assert plan_run.exit_code == EXIT_ERROR
    assert f"Week of {MONDAY:%A %Y-%m-%d}" in plan_run.output
    failing = plan_run.output.split(NOT_PASSING, 1)[1]
    assert f"({rule})" in failing
