"""Unit tests for reading the athlete's weekly constraints."""

import json
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from mycoach.constraints import AthleteConstraints, CommitmentKind, PoolLength
from mycoach.days import Weekday
from mycoach.errors import ConfigurationError

KNOWN_MINUTES = 60
"""Available minutes given for the days the tests fill."""


def _constraints() -> dict[str, Any]:
    """Build an invented constraints document.

    Returns:
        The document, as an athlete would write it.
    """
    return {
        "schema_version": 1,
        "weekly_commitments": [
            {
                "name": "Team practice",
                "kind": "practice",
                "sport": "water_polo",
                "weekdays": ["tuesday", "friday"],
                "start": "19h30",
                "duration_minutes": 75,
                "intensity": None,
                "skipped_dates": ["2030-12-27"],
            }
        ],
        "dated_commitments": [
            {
                "name": "League match",
                "kind": "match",
                "sport": "water_polo",
                "date": "2030-01-12",
                "start": None,
                "duration_minutes": None,
                "intensity": "high",
            }
        ],
        "availability": {weekday.value: {"minutes": None, "slots": []} for weekday in Weekday},
        "facilities": {
            "indoor_trainer": True,
            "treadmill": None,
            "pool": {"weekdays": [], "length_m": 25},
            "hills": {"climb_m_per_session": None, "access": None},
        },
        "preferences": {"long_run_weekdays": [], "rest_weekdays": []},
    }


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


def test_commitments_are_read_with_their_kind(tmp_path: Path) -> None:
    """A weekly practice and a dated match keep their kind, days, times and gaps."""
    constraints = _load(tmp_path, _constraints())

    (practice,) = constraints.weekly_commitments
    (match,) = constraints.dated_commitments
    assert practice.kind is CommitmentKind.PRACTICE
    assert practice.weekdays == [Weekday.TUESDAY, Weekday.FRIDAY]
    assert practice.start == time(19, 30)
    assert practice.skipped_dates == [date(2030, 12, 27)]
    assert match.kind is CommitmentKind.MATCH
    assert (match.start, match.duration_minutes) == (None, None)


def test_unknown_availability_lists_every_day_left_empty(tmp_path: Path) -> None:
    """Days with no available minutes are listed, Monday first; 0 is a known value."""
    document = _constraints()
    document["availability"]["monday"]["minutes"] = 0
    document["availability"]["sunday"] = {"minutes": KNOWN_MINUTES, "slots": ["morning"]}

    unknown = _load(tmp_path, document).unknown_availability()

    assert unknown == [
        Weekday.TUESDAY,
        Weekday.WEDNESDAY,
        Weekday.THURSDAY,
        Weekday.FRIDAY,
        Weekday.SATURDAY,
    ]


def test_pool_length_written_as_a_number_is_read(tmp_path: Path) -> None:
    """The athlete may write 25 or "25"."""
    assert _load(tmp_path, _constraints()).facilities.pool.length_m is PoolLength.SHORT


def _broken(path: tuple[str | int, ...], value: object) -> dict[str, Any]:
    """Build a document with one value replaced.

    Args:
        path: Keys and indexes down to the value.
        value: The new value.

    Returns:
        The document.
    """
    document = _constraints()
    target: Any = document
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return document


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("schema_version",), 2),
        (("surprise",), True),
        (("weekly_commitments", 0, "sport"), "padel"),
        (("weekly_commitments", 0, "kind"), "friendly"),
        (("weekly_commitments", 0, "name"), ""),
        (("weekly_commitments", 0, "start"), 70200),
        (("weekly_commitments", 0, "weekdays"), ["monday", "monday"]),
        (("weekly_commitments", 0, "extra"), 1),
        (("availability", "monday"), {"minutes": 60, "slots": []}),
        (("availability", "monday"), {"minutes": 0, "slots": ["morning"]}),
        (("availability", "monday"), {"minutes": 30, "slots": ["morning", "morning"]}),
        (("preferences",), {"long_run_weekdays": ["sunday"], "rest_weekdays": ["sunday"]}),
        (("facilities", "pool", "length_m"), 33),
        (("facilities", "treadmill"), "yes"),
        (("facilities", "indoor_trainer"), 1),
        (("weekly_commitments", 0, "skipped_dates"), ["2030-12-27", "2030-12-27"]),
        (("weekly_commitments", 0, "skipped_dates"), ["2030-12-30"]),
    ],
)
def test_wrong_or_contradictory_values_are_refused(
    tmp_path: Path, path: tuple[str | int, ...], value: object
) -> None:
    """Unknown keys or values, and values that contradict each other, stop the planner."""
    with pytest.raises(ConfigurationError):
        _load(tmp_path, _broken(path, value))


def test_a_missing_key_is_refused_even_when_it_could_be_null(tmp_path: Path) -> None:
    """Every key must be written, null when unknown, so nothing is forgotten silently."""
    document = _constraints()
    del document["weekly_commitments"][0]["intensity"]

    with pytest.raises(ConfigurationError):
        _load(tmp_path, document)


def test_missing_file_is_a_configuration_error(tmp_path: Path) -> None:
    """A missing file says where the planner looked."""
    with pytest.raises(ConfigurationError, match="constraints"):
        AthleteConstraints.load(tmp_path / "constraints.json")
