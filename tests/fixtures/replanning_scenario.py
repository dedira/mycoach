"""The invented athlete of the proposal scenario, on the Wednesday of the week proposed.

The week the model proposed in the proposal scenario is stored as the plan. On Monday
the athlete reported a run; they said they cannot train on Saturday, the day of the
week's key trail session. The rest of the week is then planned again, recorded once
against the real model with `scripts/record_replanning_responses.py`.
"""

import datetime as dt
import json
from pathlib import Path
from typing import Any

from mycoach.constraints import AthleteConstraints
from mycoach.facts import Fact, Intensity, SessionFact, SessionStatus, Sport, UnavailabilityFact
from mycoach.journal import LocalJournal
from mycoach.plan_store import LocalPlanStore, PlanAuthor
from mycoach.planning import ProposedWeek, to_plan
from mycoach.week_plan import WeekPlan, commitments_on, week_days
from mycoach.write_lock import WriteLock
from tests.fixtures import FIXTURES_DIR
from tests.fixtures.planning import constraints_document
from tests.fixtures.planning_scenario import (
    MATCH_OFFSET,
    SCENARIO_NOON,
    load_planning_recordings,
)

REPLANNING_RECORDINGS_FILE = FIXTURES_DIR / "mistral" / "replanning.json"
"""Recorded request and response pairs of the replanning scenario."""

WEEK_START = SCENARIO_NOON.date() + dt.timedelta(days=1)
"""Monday of the week planned again: the week proposed in the proposal scenario."""

REPLAN_NOON = dt.datetime.combine(WEEK_START + dt.timedelta(days=2), dt.time(12), tzinfo=dt.UTC)
"""When the athlete asks to replan: the Wednesday of that week, at noon."""

SATURDAY = WEEK_START + dt.timedelta(days=5)
"""The day the athlete cannot train."""

MESSAGE_ID = "replanning-message"
"""Message the invented facts come from."""

FACTS: list[Fact] = [
    SessionFact(
        message_id=MESSAGE_ID,
        status=SessionStatus.REPORTED,
        day=WEEK_START,
        sport=Sport.RUNNING,
        label=None,
        duration_minutes=45,
        intensity=Intensity.EASY,
        effort=3,
        in_group=False,
    ),
    UnavailabilityFact(message_id=MESSAGE_ID, day=SATURDAY),
]
"""The easy run reported on Monday, and Saturday said unavailable."""


def proposed_plan() -> WeekPlan:
    """Rebuild the week the model proposed in the proposal scenario.

    Returns:
        The plan, with the invented commitments.
    """
    (recording,) = load_planning_recordings()
    content: Any = recording["response"]["choices"][0]["message"]["content"]
    text = (
        content
        if isinstance(content, str)
        else "".join(part["text"] for part in content if part["type"] == "text")
    )
    constraints = AthleteConstraints.model_validate(constraints_document(match_offset=MATCH_OFFSET))
    commitments = commitments_on(constraints, week_days(WEEK_START))
    return to_plan(ProposedWeek.model_validate_json(text), WEEK_START, commitments)


def store_proposed_plan(data_dir: Path) -> None:
    """Store the proposed week as the plan, as the proposal scenario stores it.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    LocalPlanStore(data_dir, WriteLock(data_dir)).add(
        proposed_plan(), PlanAuthor.COACH, SCENARIO_NOON
    )


def record_facts(data_dir: Path) -> None:
    """Record the run reported on Monday and Saturday said unavailable.

    Args:
        data_dir: Data folder of the invented athlete, already prepared.
    """
    LocalJournal(data_dir, WriteLock(data_dir)).record_facts(FACTS)


def load_replanning_recordings() -> list[dict[str, Any]]:
    """Load the recorded pairs of the replanning scenario.

    Returns:
        Each recording, with the request sent, the response status and body.
    """
    recordings: list[dict[str, Any]] = json.loads(
        REPLANNING_RECORDINGS_FILE.read_text(encoding="utf-8")
    )
    return recordings
