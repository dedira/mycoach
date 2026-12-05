"""What the athlete may change on the profile page, validated before anything is written.

Each edit is a typed record the API reads, and a pure function that gives the private
file as it is after the edit, keeping every value the edit does not name.
"""

import datetime as dt
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from mycoach.athlete_profile import WEIGHT_KEY, WEIGHT_SET_ON_KEY
from mycoach.heart_rate import HeartRateProfile
from mycoach.profile_performance import (
    FTP_KEY,
    FTP_TESTED_ON_KEY,
    HEART_RATE_COPY_KEY,
    TESTED_ON_KEY,
    VMA_KEY,
    VMA_TESTED_ON_KEY,
)
from mycoach.profile_reading import JsonObject
from mycoach.rules import CoefficientSet

LIGHTEST_WEIGHT_KG = 30.0
"""Lightest weight accepted, in kilograms: below it, the value is a typing error, not an
adult athlete's weight."""

HEAVIEST_WEIGHT_KG = 250.0
"""Heaviest weight accepted, in kilograms: above it, the value is a typing error, not an
athlete's weight."""

LOWEST_HEART_RATE_BPM = 25
"""Lowest heart rate accepted, in beats per minute: below it, the value is a typing error,
not a living athlete's resting heart rate."""

HIGHEST_HEART_RATE_BPM = 250
"""Highest heart rate accepted, in beats per minute: above it, the value is a typing error,
not a human maximal heart rate."""

LOWEST_THRESHOLD_POWER_W = 30.0
"""Lowest threshold power accepted, in watts: below it, the value is a typing error."""

HIGHEST_THRESHOLD_POWER_W = 700.0
"""Highest threshold power accepted, in watts: above it, the value is a typing error, beyond
the hour power of the strongest professional riders."""

LOWEST_AEROBIC_SPEED_KMH = 5.0
"""Lowest maximal aerobic speed accepted, in kilometres per hour: below it, a walk."""

HIGHEST_AEROBIC_SPEED_KMH = 30.0
"""Highest maximal aerobic speed accepted, in kilometres per hour: above it, the value is a
typing error, beyond the fastest runners'."""

PERFORMANCE_KEYS = (
    HEART_RATE_COPY_KEY,
    TESTED_ON_KEY,
    FTP_KEY,
    FTP_TESTED_ON_KEY,
    VMA_KEY,
    VMA_TESTED_ON_KEY,
)
"""Keys of the training references the Performance section rewrites or removes."""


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


class TestedHeartRate(BaseModel):
    """A heart rate reference, with the day it was tested.

    Attributes:
        bpm: The heart rate, in beats per minute.
        tested_on: The day it was tested or measured.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    bpm: int = Field(ge=LOWEST_HEART_RATE_BPM, le=HIGHEST_HEART_RATE_BPM)
    tested_on: dt.date


class TestedPower(BaseModel):
    """The threshold power, with the day it was tested.

    Attributes:
        watts: The power, in watts.
        tested_on: The day it was tested.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    watts: float = Field(ge=LOWEST_THRESHOLD_POWER_W, le=HIGHEST_THRESHOLD_POWER_W)
    tested_on: dt.date


class TestedSpeed(BaseModel):
    """The maximal aerobic speed, with the day it was tested.

    Attributes:
        kmh: The speed, in kilometres per hour.
        tested_on: The day it was tested.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kmh: float = Field(ge=LOWEST_AEROBIC_SPEED_KMH, le=HIGHEST_AEROBIC_SPEED_KMH)
    tested_on: dt.date


class PerformanceEdit(BaseModel):
    """The Performance section as the athlete saves it; a reference left out is removed.

    Attributes:
        max_heart_rate: Maximal heart rate.
        resting_heart_rate: Resting heart rate.
        lactate_threshold_heart_rate: Heart rate at the lactate threshold.
        coefficient_set: Banister coefficient set of the heart rate impulse.
        threshold_power: Functional threshold power.
        maximal_aerobic_speed: Maximal aerobic speed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_heart_rate: TestedHeartRate | None
    resting_heart_rate: TestedHeartRate | None
    lactate_threshold_heart_rate: TestedHeartRate | None
    coefficient_set: CoefficientSet | None
    threshold_power: TestedPower | None
    maximal_aerobic_speed: TestedSpeed | None

    @model_validator(mode="after")
    def _heart_rates_that_can_be_true(self) -> Self:
        """Require the heart rate references the coach can use together.

        Returns:
            The section, unchanged.

        Raises:
            ValueError: The maximal and resting heart rates and the coefficient set are
                not given together, a lactate threshold is given without them, or the
                heart rates are not in the order resting, threshold, maximal.
        """
        trio = (self.max_heart_rate, self.resting_heart_rate, self.coefficient_set)
        given = [value is not None for value in trio]
        if any(given) and not all(given):
            raise ValueError(
                "max_heart_rate, resting_heart_rate and coefficient_set are saved together"
            )
        if self.max_heart_rate is None or self.resting_heart_rate is None:
            if self.lactate_threshold_heart_rate is not None:
                raise ValueError(
                    "lactate_threshold_heart_rate needs max_heart_rate and resting_heart_rate"
                )
            return self
        if self.resting_heart_rate.bpm >= self.max_heart_rate.bpm:
            raise ValueError("resting_heart_rate must be below max_heart_rate")
        threshold = self.lactate_threshold_heart_rate
        is_inside = threshold is None or (
            self.resting_heart_rate.bpm < threshold.bpm < self.max_heart_rate.bpm
        )
        if not is_inside:
            raise ValueError(
                "lactate_threshold_heart_rate must lie between resting_heart_rate and "
                "max_heart_rate"
            )
        return self

    def tested_after(self, today: dt.date) -> list[str]:
        """Name the references said tested after today, which cannot be true.

        Args:
            today: The athlete's today.

        Returns:
            Their names, in the order of the section.
        """
        dated = {
            "max_heart_rate": self.max_heart_rate,
            "resting_heart_rate": self.resting_heart_rate,
            "lactate_threshold_heart_rate": self.lactate_threshold_heart_rate,
            "threshold_power": self.threshold_power,
            "maximal_aerobic_speed": self.maximal_aerobic_speed,
        }
        return [
            name
            for name, reference in dated.items()
            if reference is not None and reference.tested_on > today
        ]


def heart_rate_of(edit: PerformanceEdit) -> HeartRateProfile | None:
    """Give the heart rate file as the Performance section saves it.

    Args:
        edit: The section saved.

    Returns:
        The heart rate references with their dates; None when the section gives none.
    """
    if edit.max_heart_rate is None or edit.resting_heart_rate is None:
        return None
    if edit.coefficient_set is None:
        return None
    threshold = edit.lactate_threshold_heart_rate
    return HeartRateProfile(
        max_bpm=edit.max_heart_rate.bpm,
        resting_bpm=edit.resting_heart_rate.bpm,
        coefficient_set=edit.coefficient_set,
        lactate_threshold_bpm=None if threshold is None else threshold.bpm,
        max_bpm_tested_on=edit.max_heart_rate.tested_on,
        resting_bpm_tested_on=edit.resting_heart_rate.tested_on,
        lactate_threshold_bpm_tested_on=None if threshold is None else threshold.tested_on,
    )


def with_performance(references: JsonObject, edit: PerformanceEdit) -> JsonObject:
    """Give the training references with the threshold power and aerobic speed saved.

    The copy of the heart rate references and the one date of all the tests are removed:
    the heart rate file holds the heart rate, and each reference now has its own date.

    Args:
        references: The training references as they are.
        edit: The Performance section saved.

    Returns:
        The training references after the edit, every other key kept.
    """
    kept = {key: value for key, value in references.root.items() if key not in PERFORMANCE_KEYS}
    power = edit.threshold_power
    speed = edit.maximal_aerobic_speed
    changed: dict[str, JsonValue] = {
        **(
            {}
            if power is None
            else {FTP_KEY: power.watts, FTP_TESTED_ON_KEY: power.tested_on.isoformat()}
        ),
        **(
            {}
            if speed is None
            else {VMA_KEY: speed.kmh, VMA_TESTED_ON_KEY: speed.tested_on.isoformat()}
        ),
    }
    return JsonObject({**kept, **changed})
