"""What the athlete may change on the profile page, validated before anything is written.

Each edit is a typed record the API reads, and a pure function that gives the private
file as it is after the edit, keeping every value the edit does not name.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from mycoach.athlete_profile import WEIGHT_KEY, WEIGHT_SET_ON_KEY
from mycoach.profile_reading import JsonObject

LIGHTEST_WEIGHT_KG = 30.0
"""Lightest weight accepted, in kilograms: below it, the value is a typing error, not an
adult athlete's weight."""

HEAVIEST_WEIGHT_KG = 250.0
"""Heaviest weight accepted, in kilograms: above it, the value is a typing error, not an
athlete's weight."""


class MorphologyEdit(BaseModel):
    """The Morphology section as the athlete saves it.

    Attributes:
        weight_kg: Weight in kilograms, within the plausible bounds.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    weight_kg: float = Field(ge=LIGHTEST_WEIGHT_KG, le=HEAVIEST_WEIGHT_KG)


def with_weight(references: JsonObject, edit: MorphologyEdit, on: dt.date) -> JsonObject:
    """Give the training references with the weight saved, and the day it was set.

    Args:
        references: The training references as they are.
        edit: The Morphology section saved.
        on: The day it is saved.

    Returns:
        The training references after the edit, every other key kept.
    """
    changed: dict[str, JsonValue] = {WEIGHT_KEY: edit.weight_kg, WEIGHT_SET_ON_KEY: on.isoformat()}
    return JsonObject({**references.root, **changed})
