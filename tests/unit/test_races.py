"""Unit tests for reading the target races."""

import json
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from mycoach.errors import ConfigurationError
from mycoach.facts import Sport
from mycoach.races import RacePriority, TargetRaces

TODAY = date(2030, 1, 7)
"""An invented Monday."""


def _race(day: str, label: str, **changes: object) -> dict[str, Any]:
    """Build an invented race.

    Args:
        day: Race day, ISO format.
        label: Its name.
        changes: Keys to replace.

    Returns:
        The race document.
    """
    race: dict[str, Any] = {
        "name": label,
        "sport": "trail_running",
        "date": day,
        "start": "8h00",
        "distance_km": 40,
        "climb_m": None,
        "priority": "A",
    }
    race.update(changes)
    return race


def _races(tmp_path: Path, races: list[dict[str, Any]], version: int = 1) -> TargetRaces:
    """Write invented races and read them back.

    Args:
        tmp_path: Folder for the file.
        races: The races.
        version: Schema version written.

    Returns:
        The races read.
    """
    path = tmp_path / "races.json"
    path.write_text(json.dumps({"schema_version": version, "races": races}), encoding="utf-8")
    return TargetRaces.load(path)


def test_upcoming_races_soonest_first_with_weeks_left(tmp_path: Path) -> None:
    """Past races are left out; whole weeks are counted to race day."""
    races = _races(
        tmp_path,
        [_race("2030-06-30", "late"), _race("2029-12-01", "past"), _race("2030-03-04", "early")],
    )

    upcoming = races.upcoming(TODAY)

    assert [race.name for race in upcoming] == ["early", "late"]
    assert [race.weeks_until(TODAY) for race in upcoming] == [8, 24]
    assert upcoming[0].start == time(8, 0)
    assert (upcoming[0].sport, upcoming[0].priority) == (Sport.TRAIL_RUNNING, RacePriority.A)


@pytest.mark.parametrize(
    "changes",
    [
        {"start": "08:00:00"},
        {"start": 28800},
        {"priority": "D"},
        {"sport": "orienteering"},
        {"surprise": 1},
        {"name": ""},
    ],
)
def test_a_race_that_does_not_match_is_refused(tmp_path: Path, changes: dict[str, Any]) -> None:
    """Every key is checked: start format, priority, sport, unknown keys, name."""
    with pytest.raises(ConfigurationError):
        _races(tmp_path, [_race("2030-03-04", "race", **changes)])


def test_a_file_without_any_race_is_read_and_another_version_refused(tmp_path: Path) -> None:
    """The athlete may remove every race; a file of another version is refused."""
    assert _races(tmp_path, []).races == []
    with pytest.raises(ConfigurationError):
        _races(tmp_path, [_race("2030-03-04", "race")], version=2)
