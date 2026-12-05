"""Unit tests for the profile edits: what each section saved writes, and what it refuses."""

import datetime as dt

import pytest
from pydantic import JsonValue, ValidationError

from mycoach.athlete_profile import morphology_section
from mycoach.profile_edits import (
    HEAVIEST_WEIGHT_KG,
    LIGHTEST_WEIGHT_KG,
    MorphologyEdit,
    with_weight,
)
from mycoach.profile_reading import JsonObject, StoredFile

TODAY = dt.date(2030, 3, 4)
"""Invented day of the edit."""

REFERENCES: dict[str, JsonValue] = {"weight_kg": 70, "ftp_w": 230, "notes": "free text"}
"""Invented training references, with a key the profile does not show."""


def test_the_weight_saved_is_written_with_its_day_and_the_other_keys_kept() -> None:
    """Only the weight and its day change; the planner's other keys stay as written."""
    after = with_weight(JsonObject(REFERENCES), MorphologyEdit(weight_kg=71), TODAY)

    assert after.root == {**REFERENCES, "weight_kg": 71, "weight_set_on": "2030-03-04"}


def test_the_morphology_section_shows_the_day_the_weight_was_set() -> None:
    """The day written beside the weight is read as a date."""
    after = with_weight(JsonObject(REFERENCES), MorphologyEdit(weight_kg=71), TODAY)

    section = morphology_section(
        StoredFile[JsonObject](name="training-references.json", content=after, is_unreadable=False)
    )

    assert (section.weight_kg, section.weight_set_on) == (71, TODAY)
    assert section.unreadable_values == []


@pytest.mark.parametrize(
    "weight", [0, -70, LIGHTEST_WEIGHT_KG - 0.1, HEAVIEST_WEIGHT_KG + 0.1, "seventy"]
)
def test_a_weight_that_cannot_be_true_is_refused(weight: object) -> None:
    """Zero, a negative weight, one outside the plausible bounds or text is refused."""
    with pytest.raises(ValidationError, match="weight_kg"):
        MorphologyEdit.model_validate({"weight_kg": weight})


def test_an_edit_naming_another_value_is_refused() -> None:
    """The Morphology section saves the weight only."""
    with pytest.raises(ValidationError, match="ftp_w"):
        MorphologyEdit.model_validate({"weight_kg": 70, "ftp_w": 250})
