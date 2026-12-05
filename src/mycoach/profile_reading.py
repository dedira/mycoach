"""How the profile page reads the athlete's private files, whatever the section.

A file is read with the model the coach reads it with: present, absent or not readable.
A value the athlete did not write is listed missing with what it is used for, never
filled in; a value of the training references, a free JSON object, is read on its own
and said not readable when written in a form the coach cannot use.
"""

import datetime as dt
from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    RootModel,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from mycoach.profile_value import ProfileValue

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
    ProfileValue.THRESHOLD_POWER_TESTED_ON: "Says how recent the threshold power is.",
    ProfileValue.MAXIMAL_AEROBIC_SPEED_TESTED_ON: "Says how recent the maximal aerobic speed is.",
    ProfileValue.SPORTS: (
        "Tells the coach which sports the season aims at, which complete them and which "
        "are left out, and the athlete's level in each goal sport."
    ),
    ProfileValue.RUNNING_VOLUME: (
        "Caps the running distance of the current week. It is computed from the runs "
        "recorded over the weeks the planner looks back on, once a week of history is "
        "recorded."
    ),
    ProfileValue.INTERACTION: (
        "Sets how long the coach's text is and when it gives its reasons at length."
    ),
    ProfileValue.HEALTH: "Keeps the coach's prevention and caution on the body areas at risk.",
    ProfileValue.RACES: "The phases of the season and each week are planned around the A races.",
    ProfileValue.CONSTRAINTS: (
        "Each week is planned around the commitments and the time available each day."
    ),
}
"""What each value of the profile is used for, said when it is missing."""

DAY: TypeAdapter[dt.date] = TypeAdapter(dt.date)
"""Reads a day, written `YYYY-MM-DD`."""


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


def key_reading[T](
    references: StoredFile[JsonObject], key: str, adapter: TypeAdapter[T]
) -> KeyReading[T]:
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


def not_written(readings: Mapping[ProfileValue, KeyReading[float]]) -> list[MissingValue]:
    """List the values whose key is not in the file.

    Args:
        readings: Each value read, in the order the section shows them.

    Returns:
        The missing ones, with what each is used for.
    """
    return not_written_values({value: r.is_written for value, r in readings.items()})


def not_written_values(written: Mapping[ProfileValue, bool]) -> list[MissingValue]:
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


def unreadable_names[T: BaseModel](stored: StoredFile[T]) -> list[str]:
    """Name a file that exists but cannot be read.

    Args:
        stored: The file.

    Returns:
        Its name when it cannot be read, nothing otherwise.
    """
    return [stored.name] if stored.is_unreadable else []
