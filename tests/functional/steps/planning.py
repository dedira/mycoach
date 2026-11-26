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

from mycoach.application.model import API_KEY_ENV
from mycoach.application.settings import (
    CONSTRAINTS_ENV,
    DATA_DIR_ENV,
    HEART_RATE_ENV,
    RULES_DIR_ENV,
)
from mycoach.cli.plan import main
from mycoach.cli.settings import EXIT_ERROR, EXIT_OK
from mycoach.constraints import AthleteConstraints
from mycoach.days import WEEKDAY_ORDER
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.write_lock import WriteLock
from tests.fixtures.planning import MONDAY, constraints_document, session, week
from tests.fixtures.planning_scenario import MATCH_OFFSET, PLACEHOLDER_KEY, SCENARIO_NOON, prepare

BUILT_SCENARIOS = frozenset({"AC-406", "AC-1000"})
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
    LocalPlanStore(plan_dir, WriteLock(plan_dir)).add(plan, PlanAuthor.COACH, STORED_AT)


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


PASSES = "Passes every rule."
"""Words saying the shown plan passes every rule."""


@given("the athlete's commitments, availability, races and recent activities are known")
def invented_athlete(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: object,
) -> None:
    """Write the invented athlete, recorded in the proposal scenario, and set its day.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    freeze_day(SCENARIO_NOON.date())


@when("the athlete asks the coach for next week's plan")
def ask_for_next_week(plan_run: PlanRun, capsys: pytest.CaptureFixture[str]) -> None:
    """Run the plan command that proposes next week.

    Args:
        plan_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
    """
    capsys.readouterr()
    plan_run.exit_code = main(["propose", "--week", "next"])
    plan_run.output = capsys.readouterr().out


def _stored(tmp_path: Path) -> LocalPlanStore:
    """Open the plans of the invented athlete.

    Args:
        tmp_path: Temporary directory of the test.

    Returns:
        The store.
    """
    return LocalPlanStore(tmp_path / "data", WriteLock(tmp_path / "data"))


@then("a week is stored that passes every rule")
def stored_and_passing(
    tmp_path: Path, plan_run: PlanRun, capsys: pytest.CaptureFixture[str]
) -> None:
    """The proposal succeeded, one version is stored, and showing it passes every rule.

    Args:
        tmp_path: Temporary directory of the test.
        plan_run: Run of the scenario.
        capsys: Pytest helper capturing the output.
    """
    assert plan_run.exit_code == EXIT_OK
    week_start = SCENARIO_NOON.date() + dt.timedelta(days=1)
    assert [v.version for v in _stored(tmp_path).versions(week_start)] == [1]
    assert main(["show", "--week", "next"]) == EXIT_OK
    assert PASSES in capsys.readouterr().out


@then("the fixed commitments appear at their declared times, marked as fixed")
def commitments_shown(plan_run: PlanRun) -> None:
    """The practice and the match are shown as fixed, at their declared start.

    Args:
        plan_run: Run of the scenario.
    """
    document = constraints_document()
    practice = document["weekly_commitments"][0]
    match = document["dated_commitments"][0]
    assert f"{practice['name']} (fixed practice, {practice['start']}" in plan_run.output
    assert f"{match['name']} (fixed match, {match['start']}" in plan_run.output


@then("every coached session sits in a slot the athlete has that day")
def sessions_in_slots(tmp_path: Path) -> None:
    """Each coached session of the stored week is in an available slot of its day.

    Args:
        tmp_path: Temporary directory of the test.
    """
    constraints = AthleteConstraints.model_validate(constraints_document(MATCH_OFFSET))
    stored = _stored(tmp_path).latest(SCENARIO_NOON.date() + dt.timedelta(days=1))
    assert stored is not None
    assert stored.plan.sessions
    for session_ in stored.plan.sessions:
        day = constraints.availability.of(WEEKDAY_ORDER[session_.day.weekday()])
        assert session_.slot in day.slots
