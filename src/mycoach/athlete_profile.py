"""What the coach reads about the athlete, by section, as the profile page shows it.

Each file is read with the model the coach reads it with, so the page never shows a
file the coach refuses as if it were fine. A value the athlete did not write is listed
missing with what it is used for, never filled in; a file the coach cannot read is named
by its section, with the values the coach needs that it lacks. The training references
are a free JSON object the planner reads whole, so each value the page shows is read
on its own, and one written in a form the coach cannot use is said not readable.
"""

import datetime as dt
from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    PositiveFloat,
    RootModel,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from mycoach.constraints import AthleteConstraints
from mycoach.heart_rate import HeartRateProfile
from mycoach.performance_references import PerformanceReferences
from mycoach.profile_value import ProfileValue
from mycoach.races import TargetRace, TargetRaces
from mycoach.training_zones import TrainingZonesSection

HEART_RATE_RESERVE_USE = (
    "Places a heart rate in the heart rate reserve, to estimate an effort from heart rate, "
    "cross-check the load and set the heart rate zones."
)
"""What the maximal and the resting heart rate are both used for."""

PLANNER_USE = "Given to the coach when it plans, with the other training references."
"""What a training reference that no code reads on its own is used for."""

VALUE_USES: Mapping[ProfileValue, str] = {
    ProfileValue.WEIGHT: PLANNER_USE,
    ProfileValue.WEIGHT_SET_ON: "Says how recent the weight given to the coach is.",
    ProfileValue.TESTED_ON: PLANNER_USE,
    ProfileValue.MAX_HEART_RATE: HEART_RATE_RESERVE_USE,
    ProfileValue.RESTING_HEART_RATE: HEART_RATE_RESERVE_USE,
    ProfileValue.LACTATE_THRESHOLD_HEART_RATE: (
        "Marks the heart rate from which an effort estimated from heart rate is high."
    ),
    ProfileValue.THRESHOLD_POWER: (
        "Estimates the effort of a ride from its power, and sets the power zones."
    ),
    ProfileValue.MAXIMAL_AEROBIC_SPEED: (
        "Estimates the effort of a flat run from its speed, and sets the speed zones."
    ),
    ProfileValue.RACES: "The phases of the season and each week are planned around the A races.",
    ProfileValue.CONSTRAINTS: (
        "Each week is planned around the commitments and the time available each day."
    ),
}
"""What each value of the profile is used for, said when it is missing."""

HEART_RATE_KEYS: Mapping[str, ProfileValue] = {
    "max_bpm": ProfileValue.MAX_HEART_RATE,
    "resting_bpm": ProfileValue.RESTING_HEART_RATE,
    "lactate_threshold_bpm": ProfileValue.LACTATE_THRESHOLD_HEART_RATE,
}
"""The key of each heart rate reference in the heart rate file, in the order shown."""

WEIGHT_KEY = "weight_kg"
"""Key of the weight, in kilograms, in the training references."""

WEIGHT_SET_ON_KEY = "weight_set_on"
"""Key of the day the weight was set, written `YYYY-MM-DD`, in the training references."""

TESTED_ON_KEY = "tested_on"
"""Key of the date of the tests, written `YYYY-MM-DD`, in the training references."""

FTP_KEY = "ftp_w"
"""Key of the functional threshold power, in watts, in the training references."""

VMA_KEY = "vma_kmh"
"""Key of the maximal aerobic speed, in kilometres per hour, in the training references."""

WEIGHT: TypeAdapter[float] = TypeAdapter(PositiveFloat)
"""Reads the weight, a positive number of kilograms."""

TESTED_ON: TypeAdapter[dt.date] = TypeAdapter(dt.date)
"""Reads the date of the tests."""


class JsonObject(RootModel[dict[str, JsonValue]]):
    """A JSON object, whatever its keys, as the planner reads the training references."""


class StoredFile[T: BaseModel](BaseModel):
    """A private file as the profile read it.

    Attributes:
        name: The file's name, without its folder.
        content: Its content; None when the file does not exist or cannot be read.
        is_unreadable: True when the file exists but cannot be read.
        missing_keys: Keys its model requires that the file lacks, when that is why it
            cannot be read.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    content: T | None
    is_unreadable: bool
    missing_keys: list[str] = []

    @model_validator(mode="after")
    def _one_state(self) -> Self:
        """Require a file read, absent or unreadable, never two at once.

        Returns:
            The file, unchanged.

        Raises:
            ValueError: An unreadable file holds content, or a readable one lacks keys.
        """
        has_content_unreadable = self.is_unreadable and self.content is not None
        lacks_keys_readable = bool(self.missing_keys) and not self.is_unreadable
        if has_content_unreadable or lacks_keys_readable:
            raise ValueError("a file is read, absent or unreadable, one at a time")
        return self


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
        unreadable_values: The values written in a form the coach cannot use.
        unreadable_files: The files of the section the coach cannot read, by name only.
    """

    model_config = ConfigDict(frozen=True)

    missing: list[MissingValue]
    unreadable_values: list[ProfileValue]
    unreadable_files: list[str]


class MorphologySection(SectionReading):
    """The athlete's body measurements.

    Attributes:
        weight_kg: Weight in kilograms; None when it cannot be shown.
        weight_set_on: The day the weight was set; None when not written or not readable.
    """

    weight_kg: float | None
    weight_set_on: dt.date | None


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
    """The five sections of the profile that hold values the coach reads or computes.

    The web app shows the other three itself: Profile, Health and Interaction
    preferences hold nothing the coach reads yet.

    Attributes:
        morphology: Body measurements.
        performance: Performance references.
        training_zones: Training zones computed from the performance references.
        goals: Target races.
        constraints: Constraints and availability.
    """

    model_config = ConfigDict(frozen=True)

    morphology: MorphologySection
    performance: PerformanceSection
    training_zones: TrainingZonesSection
    goals: GoalsSection
    constraints: ConstraintsSection


class KeyReading[T](BaseModel):
    """One value of the training references, read on its own.

    Attributes:
        value: The value; None when not written or not readable.
        is_written: True when its key is in the file.
    """

    model_config = ConfigDict(frozen=True)

    value: T | None
    is_written: bool

    @property
    def is_unreadable(self) -> bool:
        """Tell whether the value is written in a form the coach cannot use.

        Returns:
            True when its key is written but its value cannot be read.
        """
        return self.is_written and self.value is None


def missing_values(written: Mapping[ProfileValue, object | None]) -> list[MissingValue]:
    """List the values not written, with what each is used for.

    Args:
        written: Each value, None when not written, in the order the section shows them.

    Returns:
        The missing ones, in that order.
    """
    return [
        MissingValue(value=value, used_for=VALUE_USES[value])
        for value, content in written.items()
        if content is None
    ]


def morphology_section(references: StoredFile[JsonObject]) -> MorphologySection:
    """Build the Morphology section.

    Args:
        references: The training references.

    Returns:
        The section.
    """
    weight = _key(references, WEIGHT_KEY, WEIGHT)
    set_on = _key(references, WEIGHT_SET_ON_KEY, TESTED_ON)
    unreadable = {
        ProfileValue.WEIGHT: weight.is_unreadable,
        ProfileValue.WEIGHT_SET_ON: set_on.is_unreadable,
    }
    return MorphologySection(
        weight_kg=weight.value,
        weight_set_on=set_on.value,
        missing=[] if references.is_unreadable else _not_written({ProfileValue.WEIGHT: weight}),
        unreadable_values=[value for value, is_unreadable in unreadable.items() if is_unreadable],
        unreadable_files=_unreadable(references),
    )


def performance_section(
    heart_rate: StoredFile[HeartRateProfile], references: StoredFile[JsonObject]
) -> PerformanceSection:
    """Build the Performance section from the heart rate file and the training references.

    Args:
        heart_rate: The heart rate file, the one source of the heart rate references.
        references: The training references.

    Returns:
        The section.
    """
    beats = heart_rate.content
    effort = _performance_keys(references)
    ftp = effort[FTP_KEY]
    vma = effort[VMA_KEY]
    tested_on = _key(references, TESTED_ON_KEY, TESTED_ON)
    written = {
        ProfileValue.THRESHOLD_POWER: ftp.is_written,
        ProfileValue.MAXIMAL_AEROBIC_SPEED: vma.is_written,
        ProfileValue.TESTED_ON: tested_on.is_written,
    }
    unreadable = {
        ProfileValue.THRESHOLD_POWER: ftp.is_unreadable,
        ProfileValue.MAXIMAL_AEROBIC_SPEED: vma.is_unreadable,
        ProfileValue.TESTED_ON: tested_on.is_unreadable,
    }
    return PerformanceSection(
        tested_on=tested_on.value,
        max_heart_rate_bpm=None if beats is None else beats.max_bpm,
        resting_heart_rate_bpm=None if beats is None else beats.resting_bpm,
        lactate_threshold_bpm=None if beats is None else beats.lactate_threshold_bpm,
        threshold_power_w=ftp.value,
        maximal_aerobic_speed_kmh=vma.value,
        missing=[
            *_heart_rate_missing(heart_rate),
            *([] if references.is_unreadable else _not_written_values(written)),
        ],
        unreadable_values=[value for value, is_bad in unreadable.items() if is_bad],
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
        unreadable_values=[],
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
        unreadable_values=[],
        unreadable_files=_unreadable(constraints),
    )


def _heart_rate_missing(heart_rate: StoredFile[HeartRateProfile]) -> list[MissingValue]:
    """List the heart rate references missing, from the file or from what it lacks.

    Args:
        heart_rate: The heart rate file.

    Returns:
        Every reference when the file was never written; those the file lacks when it
        cannot be read for that; the lactate threshold when a file read has none.
    """
    if heart_rate.is_unreadable:
        lacking = set(heart_rate.missing_keys)
        return _not_written_values(
            {value: key not in lacking for key, value in HEART_RATE_KEYS.items()}
        )
    beats = heart_rate.content
    if beats is None:
        return _not_written_values(dict.fromkeys(HEART_RATE_KEYS.values(), False))
    return missing_values(
        {
            ProfileValue.MAX_HEART_RATE: beats.max_bpm,
            ProfileValue.RESTING_HEART_RATE: beats.resting_bpm,
            ProfileValue.LACTATE_THRESHOLD_HEART_RATE: beats.lactate_threshold_bpm,
        }
    )


def _key[T](references: StoredFile[JsonObject], key: str, adapter: TypeAdapter[T]) -> KeyReading[T]:
    """Read one value of the training references on its own.

    Args:
        references: The training references.
        key: Its key.
        adapter: Reads its value.

    Returns:
        The value, or why it cannot be shown.
    """
    values = {} if references.content is None else references.content.root
    if values.get(key) is None:
        return KeyReading[T](value=None, is_written=False)
    try:
        return KeyReading[T](value=adapter.validate_python(values[key]), is_written=True)
    except ValidationError:
        return KeyReading[T](value=None, is_written=True)


def _performance_keys(references: StoredFile[JsonObject]) -> dict[str, KeyReading[float]]:
    """Read the threshold power and the maximal aerobic speed together, as the effort estimate does.

    The effort estimate refuses both when either is invalid, so both are then said not
    readable. A key absent or null is not written.

    Args:
        references: The training references.

    Returns:
        Each value by its key, or why it cannot be shown.
    """
    values = {} if references.content is None else references.content.root
    written = {key: values[key] for key in (FTP_KEY, VMA_KEY) if values.get(key) is not None}
    try:
        read = PerformanceReferences.model_validate(written).model_dump()
    except ValidationError:
        return {
            key: KeyReading[float](value=None, is_written=key in written)
            for key in (FTP_KEY, VMA_KEY)
        }
    return {
        key: KeyReading[float](value=read[key], is_written=key in written)
        for key in (FTP_KEY, VMA_KEY)
    }


def _not_written(readings: Mapping[ProfileValue, KeyReading[float]]) -> list[MissingValue]:
    """List the values whose key is not in the file.

    Args:
        readings: Each value read, in the order the section shows them.

    Returns:
        The missing ones, with what each is used for.
    """
    return _not_written_values({value: r.is_written for value, r in readings.items()})


def _not_written_values(written: Mapping[ProfileValue, bool]) -> list[MissingValue]:
    """List the values not written, with what each is used for.

    Args:
        written: Whether each value is written, in the order the section shows them.

    Returns:
        The missing ones, in that order.
    """
    return [
        MissingValue(value=value, used_for=VALUE_USES[value])
        for value, is_written in written.items()
        if not is_written
    ]


def _unreadable[T: BaseModel](stored: StoredFile[T]) -> list[str]:
    """Name a file that exists but cannot be read.

    Args:
        stored: The file.

    Returns:
        Its name when it cannot be read, nothing otherwise.
    """
    return [stored.name] if stored.is_unreadable else []
