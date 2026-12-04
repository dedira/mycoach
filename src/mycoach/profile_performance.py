"""The Performance section of the profile: heart rate, threshold power and aerobic speed.

The heart rate references are read from the heart rate file, the one source of them;
the threshold power and the maximal aerobic speed from the training references, as the
effort estimate reads them. Each reference may carry the day it was tested.
"""

import datetime as dt
from collections.abc import Mapping

from pydantic import ValidationError

from mycoach.heart_rate import HeartRateProfile
from mycoach.performance_references import PerformanceReferences
from mycoach.profile_reading import (
    DAY,
    JsonObject,
    KeyReading,
    MissingValue,
    SectionReading,
    StoredFile,
    key_reading,
    missing_values,
    not_written_values,
    unreadable_names,
)
from mycoach.profile_value import ProfileValue

HEART_RATE_KEYS: Mapping[str, ProfileValue] = {
    "max_bpm": ProfileValue.MAX_HEART_RATE,
    "resting_bpm": ProfileValue.RESTING_HEART_RATE,
    "lactate_threshold_bpm": ProfileValue.LACTATE_THRESHOLD_HEART_RATE,
}
"""The key of each heart rate reference in the heart rate file, in the order shown."""

TESTED_ON_KEY = "tested_on"
"""Key of the date of the tests, written `YYYY-MM-DD`, in the training references."""

FTP_KEY = "ftp_w"
"""Key of the functional threshold power, in watts, in the training references."""

VMA_KEY = "vma_kmh"
"""Key of the maximal aerobic speed, in kilometres per hour, in the training references."""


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
    tested_on = key_reading(references, TESTED_ON_KEY, DAY)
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
            *([] if references.is_unreadable else not_written_values(written)),
        ],
        unreadable_values=[value for value, is_bad in unreadable.items() if is_bad],
        unreadable_files=[*unreadable_names(heart_rate), *unreadable_names(references)],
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
        return not_written_values(
            {value: key not in lacking for key, value in HEART_RATE_KEYS.items()}
        )
    beats = heart_rate.content
    if beats is None:
        return not_written_values(dict.fromkeys(HEART_RATE_KEYS.values(), False))
    return missing_values(
        {
            ProfileValue.MAX_HEART_RATE: beats.max_bpm,
            ProfileValue.RESTING_HEART_RATE: beats.resting_bpm,
            ProfileValue.LACTATE_THRESHOLD_HEART_RATE: beats.lactate_threshold_bpm,
        }
    )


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
