"""Unit tests for what each section of the athlete's profile shows and says missing."""

import datetime as dt

import pytest
from pydantic import ValidationError

from mycoach.athlete_profile import (
    VALUE_USES,
    HeartRateReferences,
    MissingValue,
    ProfileReferences,
    ProfileValue,
    StoredFile,
    constraints_section,
    goals_section,
    morphology_section,
    performance_section,
)
from mycoach.constraints import AthleteConstraints
from mycoach.races import TargetRaces

HEART_RATE = HeartRateReferences(max_bpm=190, resting_bpm=50, lactate_threshold_bpm=170)
"""Invented heart rate references, every one written."""

REFERENCES = ProfileReferences(
    tested_on=dt.date(2030, 1, 2), weight_kg=70.0, ftp_w=230.0, vma_kmh=16.0
)
"""Invented training references, every one written."""


def _read[T: HeartRateReferences | ProfileReferences](name: str, content: T) -> StoredFile[T]:
    """Stand for a file read as written.

    Args:
        name: The file's name.
        content: What it holds.

    Returns:
        The file read.
    """
    return StoredFile[T](name=name, content=content, is_unreadable=False)


def _missing(name: str) -> StoredFile[HeartRateReferences]:
    """Stand for a heart rate file the athlete did not write.

    Args:
        name: The file's name.

    Returns:
        The file, empty.
    """
    return StoredFile[HeartRateReferences](name=name, content=None, is_unreadable=False)


def _missing_value(value: ProfileValue) -> MissingValue:
    """Say a value missing, as the profile says it.

    Args:
        value: The value.

    Returns:
        The missing value, with what it is used for.
    """
    return MissingValue(value=value, used_for=VALUE_USES[value])


def test_every_value_written_shows_and_none_is_missing() -> None:
    """Performance takes the heart rate from its own file, the rest from the references."""
    section = performance_section(
        _read("heart_rate.json", HEART_RATE), _read("training-references.json", REFERENCES)
    )

    assert (section.max_heart_rate_bpm, section.resting_heart_rate_bpm) == (190, 50)
    assert (section.threshold_power_w, section.maximal_aerobic_speed_kmh) == (230.0, 16.0)
    assert section.missing == []
    assert section.unreadable_files == []


def test_a_resting_heart_rate_not_written_is_said_missing_and_not_filled_in() -> None:
    """The maximum still shows; the resting heart rate is missing, with what it is used for."""
    without_resting = HeartRateReferences(max_bpm=190)

    section = performance_section(
        _read("heart_rate.json", without_resting), _read("training-references.json", REFERENCES)
    )

    assert section.resting_heart_rate_bpm is None
    assert section.max_heart_rate_bpm == 190
    assert section.missing == [
        _missing_value(ProfileValue.RESTING_HEART_RATE),
        _missing_value(ProfileValue.LACTATE_THRESHOLD_HEART_RATE),
    ]


def test_a_heart_rate_file_never_written_leaves_its_three_values_missing() -> None:
    """No heart rate file: each of its values is said missing, the references still show."""
    section = performance_section(
        _missing("heart_rate.json"), _read("training-references.json", REFERENCES)
    )

    assert [m.value for m in section.missing] == [
        ProfileValue.MAX_HEART_RATE,
        ProfileValue.RESTING_HEART_RATE,
        ProfileValue.LACTATE_THRESHOLD_HEART_RATE,
    ]
    assert section.threshold_power_w == 230.0


def test_an_unreadable_file_is_named_and_its_values_are_not_said_missing() -> None:
    """A file that cannot be read is named once, instead of listing each of its values."""
    unreadable = StoredFile[ProfileReferences](
        name="training-references.json", content=None, is_unreadable=True
    )

    performance = performance_section(_read("heart_rate.json", HEART_RATE), unreadable)
    morphology = morphology_section(unreadable)

    assert performance.unreadable_files == ["training-references.json"]
    assert performance.missing == []
    assert performance.max_heart_rate_bpm == 190
    assert (morphology.weight_kg, morphology.missing) == (None, [])
    assert morphology.unreadable_files == ["training-references.json"]


def test_heart_rates_out_of_order_are_refused() -> None:
    """A resting heart rate above the maximum is not a heart rate file the profile shows."""
    with pytest.raises(ValidationError):
        HeartRateReferences(max_bpm=150, resting_bpm=160)


def test_goals_and_constraints_never_written_are_said_missing() -> None:
    """Without races or constraints, each section says what they are used for."""
    goals = goals_section(
        StoredFile[TargetRaces](name="races.json", content=None, is_unreadable=False)
    )
    constraints = constraints_section(
        StoredFile[AthleteConstraints](name="constraints.json", content=None, is_unreadable=False)
    )

    assert (goals.races, goals.missing) == ([], [_missing_value(ProfileValue.RACES)])
    assert constraints.missing == [_missing_value(ProfileValue.CONSTRAINTS)]


def test_every_value_says_what_it_is_used_for() -> None:
    """No value of the profile can be said missing without its use."""
    assert set(VALUE_USES) == set(ProfileValue)
