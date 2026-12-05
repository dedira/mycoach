"""Unit tests for the sports of the Profile section: what is refused, and what the planner reads."""

from typing import Any

import pytest
from pydantic import ValidationError

from mycoach.athlete_sports import AthleteSports, SportsEdit, sports_of
from mycoach.planning_context import PlanningContext

GOAL = {"sport": "trail_running", "role": "goal", "level": "intermediate"}
"""An invented goal sport."""

CROSS = {"sport": "road_cycling", "role": "cross_training", "level": None}
"""An invented cross-training sport."""


def test_the_file_lists_the_sports_in_the_order_of_the_coach() -> None:
    """Whatever the order of the section, the file lists the sports as the coach orders them."""
    written = sports_of(SportsEdit.model_validate({"sports": [CROSS, GOAL]}))

    assert [entry.sport.value for entry in written.sports] == ["trail_running", "road_cycling"]
    assert written.schema_version == 1


@pytest.mark.parametrize(
    ("sports", "named"),
    [
        ([{**GOAL, "level": None}], "a goal sport needs a level"),
        ([{**CROSS, "level": "advanced"}], "only a goal sport has a level"),
        ([GOAL, {**GOAL, "role": "social", "level": None}], "listed twice"),
    ],
)
def test_sports_that_cannot_be_true_are_refused(sports: list[dict[str, Any]], named: str) -> None:
    """A goal without a level, a level on another role, or a sport twice is refused."""
    with pytest.raises(ValidationError, match=named):
        SportsEdit.model_validate({"sports": sports})


def test_the_planner_reads_the_sports_only_when_said() -> None:
    """A context without sports leaves the key out; one with sports gives each."""
    without = PlanningContext.model_construct(sports=None)
    sports = AthleteSports.model_validate({"schema_version": 1, "sports": [GOAL]})
    said = PlanningContext.model_construct(sports=sports.sports)

    assert "sports" not in without.model_dump(include={"sports"})
    assert said.model_dump(include={"sports"})["sports"][0]["level"] == "intermediate"
