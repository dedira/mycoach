"""Tests of the end of a week proposal, when the week starts while the model works."""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest
import time_machine

from mycoach.application.plans import propose_next_week
from mycoach.errors import WeekStartedError
from mycoach.guardrails import GuardrailReport
from mycoach.plan_store import LocalPlanStore
from mycoach.planning import Proposal
from mycoach.week_plan import WeekPlan
from mycoach.write_lock import WriteLock
from tests.fixtures.planning_scenario import SCENARIO_NOON, prepare

ONE_DAY = dt.timedelta(days=1)
"""How far the clock moves while the model works: from Sunday noon to Monday noon."""


def test_a_week_that_started_meanwhile_is_not_stored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Asked on Sunday, answered on Monday: next week is now this week, so nothing is stored."""
    for name, value in prepare(tmp_path).items():
        monkeypatch.setenv(name, value)
    travels: list[time_machine.travel] = []

    def answer_on_monday(*_args: Any) -> Proposal:
        """Answer with a week that passes, once the clock reached Monday.

        Args:
            _args: What the planner receives, unused.

        Returns:
            The proposal.
        """
        travel = time_machine.travel(SCENARIO_NOON + ONE_DAY, tick=False)
        travel.start()
        travels.append(travel)
        return Proposal(
            plan=WeekPlan(
                week_start=SCENARIO_NOON.date() + ONE_DAY,
                commitments=[],
                sessions=[],
                rationale="Intent of the week",
            ),
            report=GuardrailReport(violations=[], notices=[]),
            attempts=[],
            usages=(),
        )

    monkeypatch.setattr("mycoach.application.plans.propose_week", answer_on_monday)
    monkeypatch.setattr("mycoach.application.plans.model_gateway", lambda: None)
    try:
        with (
            time_machine.travel(SCENARIO_NOON, tick=False),
            pytest.raises(WeekStartedError, match="ask again"),
        ):
            propose_next_week()
    finally:
        for travel in travels:
            travel.stop()

    data_dir = tmp_path / "data"
    assert (
        LocalPlanStore(data_dir, WriteLock(data_dir)).latest(SCENARIO_NOON.date() + ONE_DAY) is None
    )
