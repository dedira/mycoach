"""Unit tests for the Goals edit: the races file it writes, and the new races it refuses."""

import datetime as dt
from typing import Any

import pytest
from pydantic import ValidationError

from mycoach.goals_edit import GoalsEdit, races_of
from mycoach.races import RacePriority, TargetRace

TODAY = dt.date(2030, 1, 16)
"""Invented day of the save."""


def _race(day: str, name: str, **changes: Any) -> dict[str, Any]:
    """Write an invented race as the section sends it.

    Args:
        day: Race day, `YYYY-MM-DD`.
        name: Its name.
        **changes: Other fields changed.

    Returns:
        The race.
    """
    return {
        "name": name,
        "sport": "trail_running",
        "date": day,
        "start": None,
        "distance_km": 25,
        "climb_m": 800,
        "priority": "A",
        **changes,
    }


def test_the_races_are_written_soonest_first() -> None:
    """Whatever the order of the section, the file lists the races by date."""
    edit = GoalsEdit.model_validate(
        {"races": [_race("2030-04-07", "spring"), _race("2030-03-10", "test", priority="B")]}
    )

    written = races_of(edit)

    assert [race.name for race in written.races] == ["test", "spring"]
    assert written.races[0].priority is RacePriority.B


def test_every_race_may_be_removed() -> None:
    """A section without any race writes a file without any race."""
    assert races_of(GoalsEdit(races=[])).races == []


def test_a_new_race_before_today_is_named_and_a_recorded_one_is_not() -> None:
    """A race on a recorded past day stays, even renamed; a race added or moved there does not."""
    kept = TargetRace.model_validate(_race("2030-01-05", "just run"))
    edit = GoalsEdit.model_validate(
        {
            "races": [
                _race("2030-01-05", "just run, renamed", priority="B"),
                _race("2030-01-15", "yesterday"),
                _race("2030-01-16", "today"),
            ]
        }
    )

    assert edit.new_races_before(TODAY, [kept]) == ["races.1.date"]


def test_a_race_without_a_distance_is_refused_naming_it() -> None:
    """The distance is required: the section is refused naming it."""
    with pytest.raises(ValidationError, match="distance_km"):
        GoalsEdit.model_validate({"races": [_race("2030-03-10", "test", distance_km=None)]})


def test_a_race_listed_twice_is_refused_naming_the_second() -> None:
    """The same name on the same day twice is refused, naming the second listing."""
    races = [
        _race("2030-03-10", "Invented trail"),
        _race("2030-04-07", "Invented trail"),
        _race("2030-03-10", "Invented trail", priority="B"),
    ]

    with pytest.raises(ValidationError, match=r"races\.2: the same race is listed twice"):
        GoalsEdit.model_validate({"races": races})


def test_two_races_on_one_day_with_other_names_are_kept() -> None:
    """Two races on one day are two races when their names differ."""
    races = [_race("2030-03-10", "Invented trail"), _race("2030-03-10", "Invented night trail")]

    assert len(GoalsEdit.model_validate({"races": races}).races) == 2
