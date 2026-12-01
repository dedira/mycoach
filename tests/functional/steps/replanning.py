"""Steps of the replanning scenarios, driven through the API as the week view drives it.

The invented athlete is the one of the proposal scenario, on the Wednesday of the week
the model proposed; the model's answer to the replanning was recorded once.
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, then, when

from mycoach.application.model import API_KEY_ENV
from mycoach.job_store import JobStatus
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.week_plan import WeekPlan
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import PLACEHOLDER_KEY, prepare
from tests.fixtures.replanning_scenario import (
    REPLAN_NOON,
    SATURDAY,
    WEEK_START,
    record_facts,
    store_proposed_plan,
)
from tests.fixtures.simulated_mistral import SimulatedMistral
from tests.functional.product import CURRENT_WEEK, WEEK_REPLANS, Product

BUILT_SCENARIOS = frozenset({"AC-121"})
"""Scenarios fully built and verified here."""

PAST_DAYS = (WEEK_START, WEEK_START + dt.timedelta(days=1))
"""Monday and Tuesday, past on the Wednesday the week is planned again."""


@dataclass
class ReplanRun:
    """What the API answered while the week was planned again.

    Attributes:
        job: The replanning job, once it ended.
    """

    job: dict[str, Any] | None = None

    def result(self) -> dict[str, Any]:
        """Return the outcome of a replanning that ran to its end.

        Returns:
            The result of the job.
        """
        assert self.job is not None
        assert self.job["status"] == JobStatus.SUCCEEDED, self.job["failure"]
        result: dict[str, Any] = self.job["result"]
        return result


@pytest.fixture
def replan_run() -> ReplanRun:
    """Share what the API answered between the steps of a scenario.

    Returns:
        An empty run.
    """
    return ReplanRun()


def _store(tmp_path: Path) -> LocalPlanStore:
    """Open the plans of the invented athlete.

    Args:
        tmp_path: Temporary directory of the test.

    Returns:
        The store.
    """
    return LocalPlanStore(tmp_path / "data", WriteLock(tmp_path / "data"))


def _on_days(plan: WeekPlan, days: tuple[dt.date, ...]) -> list[str]:
    """Describe what a plan holds on some days, to compare two versions.

    Args:
        plan: A version of the week.
        days: The days.

    Returns:
        One canonical text per session and commitment on those days.
    """
    sessions = [s.model_dump_json() for s in plan.sessions if s.day in days]
    commitments = [c.model_dump_json() for c in plan.commitments if c.day in days]
    return sorted([*sessions, *commitments])


@given("the week's plan is stored and today is its Wednesday")
def stored_and_wednesday(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    freeze_day: Callable[[dt.date], None],
    mistral: SimulatedMistral,
) -> None:
    """Write the invented athlete, store the week the model proposed, and go to Wednesday.

    Args:
        tmp_path: Temporary directory of the test.
        monkeypatch: Pytest helper to change the environment.
        freeze_day: Freezes the clock.
        mistral: The simulated Mistral, replaying the recorded answers.
    """
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_KEY)
    store_proposed_plan(tmp_path / "data")
    freeze_day(REPLAN_NOON.date())


@given("a run is reported on Monday and the athlete said they cannot train on Saturday")
def monday_run_and_saturday_off(tmp_path: Path) -> None:
    """Record the facts as processed messages store them once understood.

    Args:
        tmp_path: Temporary directory of the test.
    """
    record_facts(tmp_path / "data")


@when("the athlete asks the coach to replan this week")
def ask_to_replan(replan_run: ReplanRun, product: Product) -> None:
    """Ask for the rest of the week and follow the job until it ends, as the week view does.

    Args:
        replan_run: Run of the scenario.
        product: The product's API.
    """
    replan_run.job = product.run_job(WEEK_REPLANS)


@then("the new version is the plan at once, with the coach as author")
def new_version_is_the_plan(tmp_path: Path, replan_run: ReplanRun, product: Product) -> None:
    """A second version is stored by the coach, and the week shown is that version.

    Args:
        tmp_path: Temporary directory of the test.
        replan_run: Run of the scenario.
        product: The product's API.
    """
    stored = replan_run.result()["checked"]["stored"]
    versions = _store(tmp_path).versions(WEEK_START)
    assert [(v.version, v.author) for v in versions] == [
        (1, PlanAuthor.COACH),
        (2, PlanAuthor.COACH),
    ]
    assert product.get(CURRENT_WEEK)["checked"]["stored"] == stored


@then("in it, Monday and Tuesday are unchanged")
def past_days_unchanged(tmp_path: Path) -> None:
    """Sessions and commitments of the days past are those of the first version.

    Args:
        tmp_path: Temporary directory of the test.
    """
    first, latest = _store(tmp_path).versions(WEEK_START)
    assert _on_days(latest.plan, PAST_DAYS) == _on_days(first.plan, PAST_DAYS)


@then("no coached session is planned on Saturday")
def nothing_on_saturday(tmp_path: Path) -> None:
    """The day the athlete cannot train holds no coached session in the new version.

    Args:
        tmp_path: Temporary directory of the test.
    """
    latest = _store(tmp_path).latest(WEEK_START)
    assert latest is not None
    assert [s for s in latest.plan.sessions if s.day == SATURDAY] == []


@then("the days whose sessions changed are listed, with the coach's reason")
def changed_days_listed(replan_run: ReplanRun) -> None:
    """Saturday, whose session left, is among the days changed, and a reason is given.

    Args:
        replan_run: Run of the scenario.
    """
    result = replan_run.result()
    assert f"{SATURDAY:%Y-%m-%d}" in result["changed_days"]
    assert all(day >= f"{REPLAN_NOON.date():%Y-%m-%d}" for day in result["changed_days"])
    assert result["checked"]["stored"]["plan"]["rationale"]
