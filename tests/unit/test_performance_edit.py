"""Unit tests for the Performance edit: what its save writes to each file, and what it refuses."""

import datetime as dt
from typing import Any

import pytest
from pydantic import JsonValue, ValidationError

from mycoach.heart_rate import HeartRateProfile
from mycoach.profile_edits import PerformanceEdit, heart_rate_of, with_performance
from mycoach.profile_reading import JsonObject
from mycoach.rules import CoefficientSet

TESTED = dt.date(2030, 3, 4)
"""Invented day of the tests."""

REFERENCES: dict[str, JsonValue] = {
    "tested_on": "2029-12-01",
    "ftp_w": 230,
    "vma_kmh": 15,
    "heart_rate": {"max_bpm": 190, "resting_bpm": 50},
    "weight_kg": 70,
    "notes": "free text",
}
"""Invented training references written by hand, with a copy of the heart rate."""

SECTION: dict[str, Any] = {
    "max_heart_rate": {"bpm": 190, "tested_on": "2030-03-01"},
    "resting_heart_rate": {"bpm": 50, "tested_on": "2030-03-02"},
    "lactate_threshold_heart_rate": {"bpm": 170, "tested_on": "2030-03-03"},
    "coefficient_set": "male",
    "threshold_power": {"watts": 250, "tested_on": "2030-03-04"},
    "maximal_aerobic_speed": {"kmh": 16, "tested_on": "2030-03-05"},
}
"""Invented Performance section, every reference given."""


def _edit(**changes: Any) -> PerformanceEdit:
    """Build the section with some references changed.

    Args:
        **changes: The references changed, by name.

    Returns:
        The section.
    """
    return PerformanceEdit.model_validate({**SECTION, **changes})


def test_the_training_references_keep_their_other_keys_and_lose_the_copies() -> None:
    """Power and speed are written with their dates; the heart rate copy and the one date go."""
    after = with_performance(JsonObject(REFERENCES), _edit())

    assert after.root == {
        "weight_kg": 70,
        "notes": "free text",
        "ftp_w": 250,
        "ftp_tested_on": "2030-03-04",
        "vma_kmh": 16,
        "vma_tested_on": "2030-03-05",
    }


def test_a_reference_left_out_is_removed() -> None:
    """A section without a threshold power removes it and its date."""
    after = with_performance(JsonObject(REFERENCES), _edit(threshold_power=None))

    assert "ftp_w" not in after.root
    assert "ftp_tested_on" not in after.root


def test_the_heart_rate_file_holds_each_reference_with_its_date() -> None:
    """The heart rate file is the section's heart rate, every date kept."""
    assert heart_rate_of(_edit()) == HeartRateProfile(
        max_bpm=190,
        resting_bpm=50,
        coefficient_set=CoefficientSet.MALE,
        lactate_threshold_bpm=170,
        max_bpm_tested_on=dt.date(2030, 3, 1),
        resting_bpm_tested_on=dt.date(2030, 3, 2),
        lactate_threshold_bpm_tested_on=dt.date(2030, 3, 3),
    )


def test_a_section_without_heart_rate_gives_no_heart_rate_file() -> None:
    """No maximal, resting or threshold heart rate and no coefficient set: no file."""
    edit = _edit(
        max_heart_rate=None,
        resting_heart_rate=None,
        lactate_threshold_heart_rate=None,
        coefficient_set=None,
    )

    assert heart_rate_of(edit) is None


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"resting_heart_rate": {"bpm": 195, "tested_on": "2030-03-02"}}, "resting_heart_rate"),
        (
            {"lactate_threshold_heart_rate": {"bpm": 195, "tested_on": "2030-03-03"}},
            "lactate_threshold_heart_rate",
        ),
        ({"coefficient_set": None}, "coefficient_set"),
        (
            {"max_heart_rate": None, "resting_heart_rate": None, "coefficient_set": None},
            "lactate_threshold_heart_rate",
        ),
        ({"max_heart_rate": {"bpm": 400, "tested_on": "2030-03-01"}}, "max_heart_rate"),
        ({"threshold_power": {"watts": 2000, "tested_on": "2030-03-04"}}, "threshold_power"),
        ({"maximal_aerobic_speed": {"kmh": 0, "tested_on": "2030-03-05"}}, "maximal_aerobic_speed"),
        ({"threshold_power": {"watts": 250}}, "threshold_power"),
    ],
)
def test_references_that_cannot_be_true_are_refused_naming_them(
    changes: dict[str, Any], named: str
) -> None:
    """A heart rate out of order, a reference out of bounds or without its date is refused."""
    with pytest.raises(ValidationError, match=named):
        _edit(**changes)


def test_a_reference_tested_after_today_is_named() -> None:
    """Only the references dated after today are named, in the order of the section."""
    edit = _edit(
        resting_heart_rate={"bpm": 50, "tested_on": "2030-03-05"},
        threshold_power={"watts": 250, "tested_on": "2030-03-06"},
    )

    assert edit.tested_after(TESTED) == [
        "resting_heart_rate",
        "threshold_power",
        "maximal_aerobic_speed",
    ]


def test_a_reference_tested_today_is_accepted() -> None:
    """A test made today is not after today."""
    edit = _edit(
        resting_heart_rate={"bpm": 50, "tested_on": "2030-03-04"},
        threshold_power={"watts": 250, "tested_on": "2030-03-04"},
        maximal_aerobic_speed={"kmh": 16.0, "tested_on": "2030-03-04"},
    )

    assert edit.tested_after(TESTED) == []
