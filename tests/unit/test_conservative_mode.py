"""Unit tests for conservative mode and the check-ins on a body area said painful."""

import datetime as dt
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from mycoach.athlete_health import AthleteHealth, BodyArea
from mycoach.conservative_mode import on_painful_areas, painful_areas
from mycoach.constraints import AthleteConstraints
from mycoach.facts import Sport
from mycoach.guardrail_report import Check
from mycoach.pain_check_ins import PainCheckIn, due_check_ins
from mycoach.planning_rules import ConservativeMode, PlanningRules
from tests.fixtures.planning import constraints_document, session, week

RULES_DIR = Path(__file__).parents[2] / "knowledge" / "rules"
"""The real coaching rules of the repository."""

RULES = PlanningRules.load(RULES_DIR)
"""Planning rules."""

CONSTRAINTS = AthleteConstraints.model_validate(constraints_document())
"""The invented constraints, with a water-polo practice and a match."""


def _area(area: str, status: str) -> dict[str, object]:
    """Build one invented body area of the health file.

    Args:
        area: The body area.
        status: Its status.

    Returns:
        The area as the file holds it.
    """
    return {"area": area, "history": "invented", "status": status, "last_episode": None}


def test_a_hard_session_that_loads_a_painful_area_is_refused() -> None:
    """Intervals on a painful ankle are refused; an easy run and a hard swim are not."""
    intervals = session(1, zone=5, km=6, title="Intervals")
    easy = session(2, zone=2, km=5, title="Easy run")
    swim = session(4, sport=Sport.SWIMMING, zone=5, km=None, title="Hard swim")
    plan = week(CONSTRAINTS, [intervals, easy, swim])

    report = on_painful_areas(plan, [BodyArea.ANKLE], RULES)

    assert [(f.check, f.subject) for f in report.violations] == [
        (Check.CONSERVATIVE_MODE, "Intervals")
    ]
    assert "ankle you said painful" in report.violations[0].reason


def test_a_hard_commitment_that_loads_a_painful_area_is_only_said() -> None:
    """The water-polo match loads a painful shoulder: it stays, with a notice."""
    plan = week(CONSTRAINTS, [])

    report = on_painful_areas(plan, [BodyArea.SHOULDER], RULES)

    assert report.violations == []
    assert {f.check for f in report.notices} == {Check.CONSERVATIVE_MODE}
    assert {f.subject for f in report.notices} <= {c.name for c in plan.commitments}


def test_no_painful_area_checks_nothing() -> None:
    """Without a painful area, a hard run is left to the other rules."""
    plan = week(CONSTRAINTS, [session(1, zone=5, km=6)])

    report = on_painful_areas(plan, [], RULES)

    assert (report.violations, report.notices) == ([], [])


def test_only_the_areas_said_painful_are_in_conservative_mode() -> None:
    """An area to watch or fine is not; nothing saved puts none."""
    health = AthleteHealth.model_validate(
        {
            "schema_version": 1,
            "areas": [
                _area("ankle", "fine"),
                _area("knee", "painful"),
                _area("shoulder", "to_watch"),
            ],
        }
    )

    assert painful_areas(health) == [BodyArea.KNEE]
    assert painful_areas(None) == []


def test_the_rule_says_what_loads_every_body_area() -> None:
    """A rule file leaving a body area out is refused, so no area goes unchecked."""
    values = tomllib.loads((RULES_DIR / "conservative-mode.toml").read_text(encoding="utf-8"))
    del values["loaded_by"]["neck"]

    with pytest.raises(ValidationError, match="loaded_by lacks: neck"):
        ConservativeMode.model_validate(values)


@pytest.mark.parametrize(
    ("days_since", "is_due"), [(0, True), (1, False), (2, True), (3, False), (4, True)]
)
def test_a_painful_area_is_checked_in_on_every_other_day(days_since: int, is_due: bool) -> None:
    """The check-in falls on the day of the episode, then every 48 hours."""
    episode = dt.date(2030, 1, 14)
    health = AthleteHealth.model_validate(
        {
            "schema_version": 1,
            "areas": [
                {**_area("ankle", "painful"), "last_episode": episode.isoformat()},
                _area("knee", "to_watch"),
            ],
        }
    )

    due = due_check_ins(health, episode + dt.timedelta(days=days_since), RULES.conservative)

    assert due == ([PainCheckIn(area=BodyArea.ANKLE, since=episode)] if is_due else [])


def test_a_painful_area_without_its_day_is_checked_in_every_day() -> None:
    """Without the last episode, the coach cannot count: it asks every day, day missing."""
    health = AthleteHealth.model_validate(
        {"schema_version": 1, "areas": [_area("calf", "painful")]}
    )

    due = due_check_ins(health, dt.date(2030, 1, 15), RULES.conservative)

    assert due == [PainCheckIn(area=BodyArea.CALF, since=None)]
    assert due_check_ins(None, dt.date(2030, 1, 15), RULES.conservative) == []
