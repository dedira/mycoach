"""Unit tests for reading the athlete's weekly constraints."""

import json
from datetime import time
from pathlib import Path
from typing import Any

import pytest

from mycoach.constraints import AthleteConstraints, PoolLength
from mycoach.days import Weekday
from mycoach.errors import ConfigurationError

KNOWN_MINUTES = 60
"""Available minutes given for the days the tests fill."""


def _constraints(**changes: Any) -> dict[str, Any]:
    """Build an invented constraints document.

    Args:
        changes: Top-level keys to replace.

    Returns:
        The document, as the athlete would write it.
    """
    day: dict[str, object] = {"minutes": None, "slots": []}
    document: dict[str, Any] = {
        "schema_version": 1,
        "weekly_commitments": [
            {
                "name": "Team practice",
                "sport": "water_polo",
                "weekdays": ["tuesday", "friday"],
                "start": "19h30",
                "duration_minutes": 90,
            }
        ],
        "dated_commitments": [],
        "availability": {weekday.value: dict(day) for weekday in Weekday},
        "facilities": {
            "indoor_trainer": True,
            "treadmill": None,
            "pool": {"weekdays": [], "length_m": 25},
            "hills": {"climb_m_per_session": None, "access": None},
        },
        "preferences": {"long_run_weekdays": [], "rest_weekdays": []},
    }
    document.update(changes)
    return document


def _load(tmp_path: Path, document: dict[str, Any]) -> AthleteConstraints:
    """Write a document and read it back.

    Args:
        tmp_path: Folder for the file.
        document: The document.

    Returns:
        The constraints.
    """
    path = tmp_path / "constraints.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return AthleteConstraints.load(path)


@pytest.mark.parametrize("written", ["19h30", "19:30", " 19:30 "])
def test_start_time_is_read_in_either_spelling(tmp_path: Path, written: str) -> None:
    """A start time written with "h" or ":" is the same time."""
    document = _constraints()
    document["weekly_commitments"][0]["start"] = written

    (commitment,) = _load(tmp_path, document).weekly_commitments

    assert commitment.start == time(19, 30)
    assert commitment.weekdays == [Weekday.TUESDAY, Weekday.FRIDAY]


@pytest.mark.parametrize("written", ["7pm", "25:00", "19h7", "evening"])
def test_start_time_that_is_not_a_time_is_refused(tmp_path: Path, written: str) -> None:
    """A start time the code cannot read stops the planner instead of being guessed."""
    document = _constraints()
    document["weekly_commitments"][0]["start"] = written

    with pytest.raises(ConfigurationError):
        _load(tmp_path, document)


def test_unknown_availability_lists_the_days_left_empty(tmp_path: Path) -> None:
    """Days with no available minutes are listed, Monday first; 0 is a known value."""
    document = _constraints()
    document["availability"]["monday"]["minutes"] = 0
    document["availability"]["sunday"]["minutes"] = KNOWN_MINUTES

    constraints = _load(tmp_path, document)

    assert Weekday.MONDAY not in constraints.unknown_availability()
    assert Weekday.SUNDAY not in constraints.unknown_availability()
    assert constraints.unknown_availability()[0] is Weekday.TUESDAY


def test_pool_length_written_as_a_number_is_read(tmp_path: Path) -> None:
    """The athlete may write 25 or "25"."""
    assert _load(tmp_path, _constraints()).facilities.pool.length_m is PoolLength.SHORT


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": 2},
        {"weekly_commitments": [{"name": "x", "sport": "padel", "weekdays": ["monday"]}]},
        {"surprise": True},
    ],
)
def test_file_that_does_not_match_is_refused(tmp_path: Path, changes: dict[str, Any]) -> None:
    """An unknown version, sport or key is refused, never ignored."""
    with pytest.raises(ConfigurationError):
        _load(tmp_path, _constraints(**changes))


def test_missing_file_is_a_configuration_error(tmp_path: Path) -> None:
    """A missing file says where the planner looked."""
    with pytest.raises(ConfigurationError, match="constraints"):
        AthleteConstraints.load(tmp_path / "constraints.json")
