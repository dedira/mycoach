"""Unit tests for reading the target races."""

import json
from datetime import date
from pathlib import Path

import pytest

from mycoach.errors import ConfigurationError
from mycoach.races import TargetRaces

TODAY = date(2030, 1, 7)
"""An invented Monday."""


def _races(tmp_path: Path, races: list[dict[str, object]]) -> TargetRaces:
    """Write invented races and read them back.

    Args:
        tmp_path: Folder for the file.
        races: The races.

    Returns:
        The races read.
    """
    path = tmp_path / "races.json"
    path.write_text(json.dumps({"schema_version": 1, "races": races}), encoding="utf-8")
    return TargetRaces.load(path)


def _race(day: str, name: str) -> dict[str, object]:
    """Build an invented race.

    Args:
        day: Race day, ISO format.
        name: Its name.

    Returns:
        The race document.
    """
    return {
        "name": name,
        "date": day,
        "start": None,
        "distance_km": 40,
        "climb_m": None,
        "priority": "A",
    }


def test_upcoming_races_soonest_first_with_weeks_left(tmp_path: Path) -> None:
    """Past races are left out; whole weeks are counted to race day."""
    races = _races(
        tmp_path,
        [_race("2030-06-30", "late"), _race("2029-12-01", "past"), _race("2030-03-04", "early")],
    )

    upcoming = races.upcoming(TODAY)

    assert [race.name for race in upcoming] == ["early", "late"]
    assert [race.weeks_until(TODAY) for race in upcoming] == [8, 24]


def test_a_season_needs_a_race(tmp_path: Path) -> None:
    """A file without any race is refused."""
    with pytest.raises(ConfigurationError):
        _races(tmp_path, [])
