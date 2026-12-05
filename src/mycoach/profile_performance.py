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
from mycoach.rules import CoefficientSet

HEART_RATE_KEYS: Mapping[str, ProfileValue] = {
    "max_bpm": ProfileValue.MAX_HEART_RATE,
    "resting_bpm": ProfileValue.RESTING_HEART_RATE,
    "lactate_threshold_bpm": ProfileValue.LACTATE_THRESHOLD_HEART_RATE,
}
"""The key of each heart rate reference in the heart rate file, in the order shown."""

TESTED_ON_KEY = "tested_on"
"""Key of one date for all the tests, written `YYYY-MM-DD`, in training references not yet
saved from the Performance section, which writes a date for each reference instead."""

FTP_KEY = "ftp_w"
"""Key of the functional threshold power, in watts, in the training references."""

VMA_KEY = "vma_kmh"
"""Key of the maximal aerobic speed, in kilometres per hour, in the training references."""

HEART_RATE_COPY_KEY = "heart_rate"
"""Key of a copy of the heart rate references the athlete once kept in the training
references; the heart rate file is their one source, and the Performance section's save
removes the copy."""

FTP_TESTED_ON_KEY = "ftp_tested_on"
"""Key of the day the threshold power was tested, `YYYY-MM-DD`, in the training references."""

VMA_TESTED_ON_KEY = "vma_tested_on"
"""Key of the day the maximal aerobic speed was tested, `YYYY-MM-DD`, in the training
references."""


class PerformanceSection(SectionReading):
    """The athlete's performance references.

    Attributes:
        max_heart_rate_bpm: Maximal heart rate.
        max_heart_rate_tested_on: The day it was tested.
        resting_heart_rate_bpm: Resting heart rate.
        resting_heart_rate_tested_on: The day it was measured.
        lactate_threshold_bpm: Heart rate at the lactate threshold.
        lactate_threshold_tested_on: The day it was tested.
        coefficient_set: Banister coefficient set of the heart rate impulse.
        threshold_power_w: Functional threshold power, in watts.
        threshold_power_tested_on: The day it was tested; the one date of all the tests
            when it has no day of its own.
        maximal_aerobic_speed_kmh: Maximal aerobic speed, in kilometres per hour.
        maximal_aerobic_speed_tested_on: The day it was tested; the one date of all the
            tests when it has no day of its own.
    """

    max_heart_rate_bpm: int | None
    max_heart_rate_tested_on: dt.date | None
    resting_heart_rate_bpm: int | None
    resting_heart_rate_tested_on: dt.date | None
    lactate_threshold_bpm: int | None
    lactate_threshold_tested_on: dt.date | None
    coefficient_set: CoefficientSet | None
    threshold_power_w: float | None
    threshold_power_tested_on: dt.date | None
    maximal_aerobic_speed_kmh: float | None
    maximal_aerobic_speed_tested_on: dt.date | None


def performance_section(
    heart_rate: StoredFile[HeartRateProfile], references: StoredFile[JsonObject]
) -> PerformanceSection:
    """Build the Performance section from the heart rate file and the training references.

    Args:
        heart_rate: The heart rate file, the one source of the heart rate references.
        references: The training references.

    Returns:
        The section. A date is never listed missing: a reference without one shows alone.
    """
    beats = heart_rate.content
    effort = _performance_keys(references)
    ftp = effort[FTP_KEY]
    vma = effort[VMA_KEY]
    tested_on = key_reading(references, TESTED_ON_KEY, DAY)
    ftp_tested_on = key_reading(references, FTP_TESTED_ON_KEY, DAY)
    vma_tested_on = key_reading(references, VMA_TESTED_ON_KEY, DAY)
    written = {
        ProfileValue.THRESHOLD_POWER: ftp.is_written,
        ProfileValue.MAXIMAL_AEROBIC_SPEED: vma.is_written,
    }
    unreadable = {
        ProfileValue.THRESHOLD_POWER: ftp.is_unreadable,
        ProfileValue.THRESHOLD_POWER_TESTED_ON: ftp_tested_on.is_unreadable,
        ProfileValue.MAXIMAL_AEROBIC_SPEED: vma.is_unreadable,
        ProfileValue.MAXIMAL_AEROBIC_SPEED_TESTED_ON: vma_tested_on.is_unreadable,
        ProfileValue.TESTED_ON: tested_on.is_unreadable,
    }
    return PerformanceSection(
        max_heart_rate_bpm=None if beats is None else beats.max_bpm,
        max_heart_rate_tested_on=None if beats is None else beats.max_bpm_tested_on,
        resting_heart_rate_bpm=None if beats is None else beats.resting_bpm,
        resting_heart_rate_tested_on=None if beats is None else beats.resting_bpm_tested_on,
        lactate_threshold_bpm=None if beats is None else beats.lactate_threshold_bpm,
        lactate_threshold_tested_on=(
            None if beats is None else beats.lactate_threshold_bpm_tested_on
        ),
        coefficient_set=None if beats is None else beats.coefficient_set,
        threshold_power_w=ftp.value,
        threshold_power_tested_on=_own_day_or_all_tests(ftp, ftp_tested_on, tested_on),
        maximal_aerobic_speed_kmh=vma.value,
        maximal_aerobic_speed_tested_on=_own_day_or_all_tests(vma, vma_tested_on, tested_on),
        missing=[
            *_heart_rate_missing(heart_rate),
            *([] if references.is_unreadable else not_written_values(written)),
        ],
        unreadable_values=[value for value, is_bad in unreadable.items() if is_bad],
        unreadable_files=[*unreadable_names(heart_rate), *unreadable_names(references)],
    )


def _own_day_or_all_tests(
    reference: KeyReading[float], own: KeyReading[dt.date], all_tests: KeyReading[dt.date]
) -> dt.date | None:
    """Give the day a reference was tested, from training references maybe not yet saved.

    A reference saved from the section has a day of its own. One written by hand before
    may only have the one date of all the tests, which then is its day. A day of its own
    that cannot be read is never replaced by that date: it is said not readable instead.

    Args:
        reference: The reference itself.
        own: The reference's own day.
        all_tests: The one date of all the tests.

    Returns:
        The day, None when the reference is not written, or neither day is written and
        readable.
    """
    if not reference.is_written:
        return None
    if own.is_written:
        return own.value
    return all_tests.value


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
