"""Unit tests for the check-ins on a body area the athlete said painful."""

import datetime as dt
from pathlib import Path

import pytest

from mycoach.athlete_health import AthleteHealth, BodyArea
from mycoach.pain_check_ins import PainCheckIn, due_check_ins
from mycoach.planning_rules import ConservativeMode

RULE = ConservativeMode.load(Path(__file__).parents[2] / "knowledge" / "rules")
"""The real conservative mode rule of the repository."""


def _area(area: str, status: str) -> dict[str, object]:
    """Build one invented body area of the health file.

    Args:
        area: The body area.
        status: Its status.

    Returns:
        The area as the file holds it.
    """
    return {"area": area, "history": "invented", "status": status, "last_episode": None}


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

    due = due_check_ins(health, episode + dt.timedelta(days=days_since), RULE)

    assert due == ([PainCheckIn(area=BodyArea.ANKLE, since=episode)] if is_due else [])


def test_a_painful_area_without_its_day_is_checked_in_every_day() -> None:
    """Without the last episode, the coach cannot count: it asks every day, day missing."""
    health = AthleteHealth.model_validate(
        {"schema_version": 1, "areas": [_area("calf", "painful")]}
    )

    due = due_check_ins(health, dt.date(2030, 1, 15), RULE)

    assert due == [PainCheckIn(area=BodyArea.CALF, since=None)]
    assert due_check_ins(None, dt.date(2030, 1, 15), RULE) == []


def test_a_painful_area_whose_episode_is_still_to_come_is_checked_in_every_day() -> None:
    """A last episode after today cannot be counted from: the coach asks every day."""
    episode = dt.date(2030, 1, 20)
    health = AthleteHealth.model_validate(
        {
            "schema_version": 1,
            "areas": [{**_area("ankle", "painful"), "last_episode": episode.isoformat()}],
        }
    )

    for today in (dt.date(2030, 1, 15), dt.date(2030, 1, 16)):
        assert due_check_ins(health, today, RULE) == [
            PainCheckIn(area=BodyArea.ANKLE, since=episode)
        ]
