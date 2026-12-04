"""What the coach reads about the athlete, by section, as the profile page shows it.

Each value comes from one private file, validated into a typed model. A value the
athlete did not write is listed missing with what it is used for, never filled in; a
file that cannot be read is named by its section instead.
"""

import datetime as dt
import itertools
from collections.abc import Mapping
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, PositiveFloat, PositiveInt, model_validator

from mycoach.constraints import AthleteConstraints
from mycoach.races import TargetRace, TargetRaces


class ProfileValue(StrEnum):
    """A value of the profile the coach reads, which may be missing."""

    WEIGHT = "weight"
    TESTED_ON = "tested_on"
    MAX_HEART_RATE = "max_heart_rate"
    RESTING_HEART_RATE = "resting_heart_rate"
    LACTATE_THRESHOLD_HEART_RATE = "lactate_threshold_heart_rate"
    THRESHOLD_POWER = "threshold_power"
    MAXIMAL_AEROBIC_SPEED = "maximal_aerobic_speed"
    RACES = "races"
    CONSTRAINTS = "constraints"


HEART_RATE_RESERVE_USE = (
    "Places a heart rate in the heart rate reserve, to estimate an effort from heart rate "
    "and cross-check the load."
)
"""What the maximal and the resting heart rate are both used for."""

VALUE_USES: Mapping[ProfileValue, str] = {
    ProfileValue.WEIGHT: "Given to the coach when it plans.",
    ProfileValue.TESTED_ON: (
        "Given to the coach when it plans, to judge how recent the references are."
    ),
    ProfileValue.MAX_HEART_RATE: HEART_RATE_RESERVE_USE,
    ProfileValue.RESTING_HEART_RATE: HEART_RATE_RESERVE_USE,
    ProfileValue.LACTATE_THRESHOLD_HEART_RATE: (
        "Marks the heart rate from which an effort estimated from heart rate is high."
    ),
    ProfileValue.THRESHOLD_POWER: "Estimates the effort of a ride from its power.",
    ProfileValue.MAXIMAL_AEROBIC_SPEED: "Estimates the effort of a flat run from its speed.",
    ProfileValue.RACES: "The phases of the season and each week are planned around the A races.",
    ProfileValue.CONSTRAINTS: (
        "Each week is planned around the commitments and the time available each day."
    ),
}
"""What each value of the profile is used for, said when it is missing."""


class HeartRateReferences(BaseModel):
    """The heart rate references of the athlete's heart rate file, each one optional.

    Attributes:
        max_bpm: Maximal heart rate; None when not written.
        resting_bpm: Resting heart rate; None when not written.
        lactate_threshold_bpm: Heart rate at the lactate threshold; None when not written.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    max_bpm: PositiveInt | None = None
    resting_bpm: PositiveInt | None = None
    lactate_threshold_bpm: PositiveInt | None = None

    @model_validator(mode="after")
    def _in_order(self) -> Self:
        """Require the written heart rates in order: resting, threshold, maximal.

        Returns:
            The references, unchanged.

        Raises:
            ValueError: Two written heart rates are out of order.
        """
        written = [
            bpm
            for bpm in (self.resting_bpm, self.lactate_threshold_bpm, self.max_bpm)
            if bpm is not None
        ]
        is_in_order = all(lower < higher for lower, higher in itertools.pairwise(written))
        if not is_in_order:
            raise ValueError("resting, lactate threshold and maximal heart rates out of order")
        return self


class ProfileReferences(BaseModel):
    """The values of the athlete's training references the profile shows, each optional.

    Attributes:
        tested_on: When the references were tested; None when not written.
        weight_kg: Weight in kilograms; None when not written.
        ftp_w: Functional threshold power in watts; None when not written.
        vma_kmh: Maximal aerobic speed in kilometres per hour; None when not written.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    tested_on: dt.date | None = None
    weight_kg: PositiveFloat | None = None
    ftp_w: PositiveFloat | None = None
    vma_kmh: PositiveFloat | None = None


class MissingValue(BaseModel):
    """A value the coach reads that the athlete did not write.

    Attributes:
        value: The value.
        used_for: What the coach uses it for.
    """

    model_config = ConfigDict(frozen=True)

    value: ProfileValue
    used_for: str


class SectionReading(BaseModel):
    """What a section could not show.

    Attributes:
        missing: The values the athlete did not write, in the order the section shows them.
        unreadable_files: The files of the section that exist but cannot be read, by
            name only.
    """

    model_config = ConfigDict(frozen=True)

    missing: list[MissingValue]
    unreadable_files: list[str]


class MorphologySection(SectionReading):
    """The athlete's body measurements.

    Attributes:
        weight_kg: Weight in kilograms; None when missing or unreadable.
    """

    weight_kg: float | None


class PerformanceSection(SectionReading):
    """The athlete's performance references.

    Attributes:
        tested_on: When the training references were tested.
        max_heart_rate_bpm: Maximal heart rate.
        resting_heart_rate_bpm: Resting heart rate.
        lactate_threshold_bpm: Heart rate at the lactate threshold.
        threshold_power_w: Functional threshold power, in watts.
        maximal_aerobic_speed_kmh: Maximal aerobic speed, in kilometres per hour.
    """

    tested_on: dt.date | None
    max_heart_rate_bpm: int | None
    resting_heart_rate_bpm: int | None
    lactate_threshold_bpm: int | None
    threshold_power_w: float | None
    maximal_aerobic_speed_kmh: float | None


class GoalsSection(SectionReading):
    """The races the season is planned for.

    Attributes:
        races: The races, in the order the athlete wrote them; none when missing or
            unreadable.
    """

    races: list[TargetRace]


class ConstraintsSection(SectionReading):
    """The athlete's commitments, availability, facilities and preferences.

    Attributes:
        constraints: The constraints; None when missing or unreadable.
    """

    constraints: AthleteConstraints | None


class AthleteProfile(BaseModel):
    """The sections of the profile that hold values the coach reads.

    The Profile, Health and Interaction preferences sections hold none yet, and the
    Training zones are computed from the Performance references.

    Attributes:
        morphology: Body measurements.
        performance: Performance references.
        goals: Target races.
        constraints: Constraints and availability.
    """

    model_config = ConfigDict(frozen=True)

    morphology: MorphologySection
    performance: PerformanceSection
    goals: GoalsSection
    constraints: ConstraintsSection


class StoredFile[T: BaseModel](BaseModel):
    """A private file as the profile read it.

    Attributes:
        name: The file's name, without its folder.
        content: Its content; None when the file does not exist or cannot be read.
        is_unreadable: True when the file exists but cannot be read.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    content: T | None
    is_unreadable: bool


def missing_values(written: Mapping[ProfileValue, object | None]) -> list[MissingValue]:
    """List the values not written, with what each is used for.

    Args:
        written: Each value of a readable file, None when not written, in the order the
            section shows them.

    Returns:
        The missing ones, in that order.
    """
    return [
        MissingValue(value=value, used_for=VALUE_USES[value])
        for value, content in written.items()
        if content is None
    ]


def morphology_section(references: StoredFile[ProfileReferences]) -> MorphologySection:
    """Build the Morphology section.

    Args:
        references: The training references.

    Returns:
        The section.
    """
    content = references.content
    weight = None if content is None else content.weight_kg
    return MorphologySection(
        weight_kg=weight,
        missing=[] if references.is_unreadable else missing_values({ProfileValue.WEIGHT: weight}),
        unreadable_files=_unreadable(references),
    )


def performance_section(
    heart_rate: StoredFile[HeartRateReferences], references: StoredFile[ProfileReferences]
) -> PerformanceSection:
    """Build the Performance section from the heart rate file and the training references.

    Args:
        heart_rate: The heart rate file, the one source of the heart rate references.
        references: The training references.

    Returns:
        The section.
    """
    beats = heart_rate.content or HeartRateReferences()
    tested = references.content or ProfileReferences()
    from_heart_rate = {
        ProfileValue.MAX_HEART_RATE: beats.max_bpm,
        ProfileValue.RESTING_HEART_RATE: beats.resting_bpm,
        ProfileValue.LACTATE_THRESHOLD_HEART_RATE: beats.lactate_threshold_bpm,
    }
    from_references = {
        ProfileValue.THRESHOLD_POWER: tested.ftp_w,
        ProfileValue.MAXIMAL_AEROBIC_SPEED: tested.vma_kmh,
        ProfileValue.TESTED_ON: tested.tested_on,
    }
    return PerformanceSection(
        tested_on=tested.tested_on,
        max_heart_rate_bpm=beats.max_bpm,
        resting_heart_rate_bpm=beats.resting_bpm,
        lactate_threshold_bpm=beats.lactate_threshold_bpm,
        threshold_power_w=tested.ftp_w,
        maximal_aerobic_speed_kmh=tested.vma_kmh,
        missing=[
            *([] if heart_rate.is_unreadable else missing_values(from_heart_rate)),
            *([] if references.is_unreadable else missing_values(from_references)),
        ],
        unreadable_files=[*_unreadable(heart_rate), *_unreadable(references)],
    )


def goals_section(races: StoredFile[TargetRaces]) -> GoalsSection:
    """Build the Goals section.

    Args:
        races: The races file.

    Returns:
        The section.
    """
    listed = [] if races.content is None else races.content.races
    return GoalsSection(
        races=listed,
        missing=[] if races.is_unreadable else missing_values({ProfileValue.RACES: listed or None}),
        unreadable_files=_unreadable(races),
    )


def constraints_section(constraints: StoredFile[AthleteConstraints]) -> ConstraintsSection:
    """Build the Constraints and availability section.

    Args:
        constraints: The constraints file.

    Returns:
        The section.
    """
    return ConstraintsSection(
        constraints=constraints.content,
        missing=[]
        if constraints.is_unreadable
        else missing_values({ProfileValue.CONSTRAINTS: constraints.content}),
        unreadable_files=_unreadable(constraints),
    )


def _unreadable[T: BaseModel](stored: StoredFile[T]) -> list[str]:
    """Name a file that exists but cannot be read.

    Args:
        stored: The file.

    Returns:
        Its name when it cannot be read, nothing otherwise.
    """
    return [stored.name] if stored.is_unreadable else []
