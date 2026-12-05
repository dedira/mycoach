"""Profile edits: each section saved rewrites its private files, under the write lock.

A file is read under the lock, changed by the section's edit, then replaced all at once.
Every writer of the app holds the same lock, so the last save wins only against the athlete
editing the file by hand. A file that exists but cannot be read is never rewritten: the
athlete fixes it first, as the page says.
"""

import datetime as dt
import json
import logging
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mycoach.application.profile import athlete_profile
from mycoach.application.settings import (
    heart_rate_path,
    races_path,
    references_path,
    write_lock,
)
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private
from mycoach.errors import (
    ConfigurationError,
    FutureDayError,
    PastRaceError,
    ProfileFileUnreadableError,
)
from mycoach.goals_edit import GoalsEdit, races_of
from mycoach.heart_rate import HeartRateProfile
from mycoach.profile_edits import (
    MorphologyEdit,
    PerformanceEdit,
    heart_rate_of,
    with_performance,
    with_weight,
)
from mycoach.profile_reading import JsonObject
from mycoach.races import TargetRace, TargetRaces

LOGGER = logging.getLogger(__name__)

JSON_INDENT = 2
"""Indentation of a private file the profile page writes, for a reader opening it."""


def save_morphology(edit: MorphologyEdit) -> AthleteProfile:
    """Save the Morphology section: the weight, set today.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        ProfileFileUnreadableError: The training references cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    today = dt.datetime.now().astimezone().date()
    with write_lock().held():
        path = references_path()
        _write_object(path, with_weight(_read_object(path), edit, today))
    return athlete_profile()


def save_performance(edit: PerformanceEdit) -> AthleteProfile:
    """Save the Performance section: the heart rate file and the training references.

    Both files are read before either is written, so a file that cannot be read leaves
    both as they were; when the training references cannot be written, the heart rate
    file is put back as it was, byte for byte, and the error of the training references
    is the one raised, a failure to put the file back being logged. The heart rate file is
    removed when the section gives no heart rate; the copy of the heart rate in the
    training references is removed in any case.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        FutureDayError: A reference is said tested after today.
        ProfileFileUnreadableError: A file of the section cannot be read.
        ConfigurationError: A file cannot be written or removed.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    future = edit.tested_after(dt.datetime.now().astimezone().date())
    if future:
        raise FutureDayError(f"{', '.join(future)}: a test day cannot be after today")
    with write_lock().held():
        references = _read_object(references_path())
        beats_path = heart_rate_path()
        before = _heart_rate_text(beats_path)
        beats = heart_rate_of(edit)
        _write_heart_rate(
            beats_path,
            None
            if beats is None
            else beats.model_dump_json(indent=JSON_INDENT, exclude_none=True) + "\n",
        )
        try:
            _write_object(references_path(), with_performance(references, edit))
        except ConfigurationError:
            _put_heart_rate_back(beats_path, before)
            raise
    return athlete_profile()


def _put_heart_rate_back(path: Path, before: str | None) -> None:
    """Put the heart rate file back as it was before a save that failed halfway.

    A failure here is logged, never raised: the caller raises the error that stopped the
    save, which says what the athlete has to fix.

    Args:
        path: The heart rate file.
        before: What it held, None when it did not exist.
    """
    try:
        _write_heart_rate(path, before)
    except ConfigurationError:
        LOGGER.exception("%s could not be put back after a failed save", path.name)


def save_goals(edit: GoalsEdit) -> AthleteProfile:
    """Save the Goals section: every target race, soonest first.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        PastRaceError: A race added or moved is dated before today.
        ProfileFileUnreadableError: The races file cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    today = dt.datetime.now().astimezone().date()
    with write_lock().held():
        path = races_path()
        before = edit.new_races_before(today, _recorded_races(path))
        if before:
            raise PastRaceError(
                f"{', '.join(before)}: a race cannot be added or moved before today"
            )
        replace_private(path, races_of(edit).model_dump_json(indent=JSON_INDENT) + "\n")
    return athlete_profile()


def _recorded_races(path: Path) -> list[TargetRace]:
    """Read the races recorded before a save.

    Args:
        path: The races file.

    Returns:
        Its races, none when it does not exist.

    Raises:
        ProfileFileUnreadableError: The file exists but the coach cannot read it.
    """
    if not path.exists():
        return []
    try:
        return TargetRaces.model_validate_json(path.read_bytes()).races
    except (OSError, ValidationError) as error:
        raise unreadable_file_error(path) from error


def _write_heart_rate(path: Path, text: str | None) -> None:
    """Replace the heart rate file, or remove it; the caller holds the write lock.

    Args:
        path: The heart rate file.
        text: What it holds, None to remove it.

    Raises:
        ConfigurationError: The file cannot be written or removed.
    """
    if text is None:
        _remove(path)
    else:
        replace_private(path, text)


def _write_object(path: Path, content: JsonObject) -> None:
    """Replace a private JSON object file all at once; the caller holds the write lock.

    Args:
        path: The file; one that does not exist is written new.
        content: What it holds after the edit.

    Raises:
        ConfigurationError: The file cannot be written.
    """
    replace_private(path, json.dumps(content.root, indent=JSON_INDENT, ensure_ascii=False) + "\n")


def _read_object(path: Path) -> JsonObject:
    """Read a private JSON object file as it is.

    Args:
        path: The file.

    Returns:
        What it holds, an empty object when it does not exist.

    Raises:
        ProfileFileUnreadableError: The file exists but cannot be read as a JSON object.
    """
    if not path.exists():
        return JsonObject({})
    try:
        return JsonObject.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise unreadable_file_error(path) from error


def _heart_rate_text(path: Path) -> str | None:
    """Read the heart rate file as it is, to put it back if the save fails halfway.

    Its line endings are kept, so a file put back is the same byte for byte.

    A file the coach cannot read is refused, as every section refuses one: it may hold
    what the athlete wrote by hand and has yet to fix, which a save would erase unseen.

    Args:
        path: The heart rate file.

    Returns:
        Its text, None when it does not exist.

    Raises:
        ProfileFileUnreadableError: The file exists but the coach cannot read it.
    """
    if not path.exists():
        return None
    try:
        text = path.read_bytes().decode("utf-8")
        HeartRateProfile.model_validate_json(text)
    except (OSError, ValueError) as error:
        raise unreadable_file_error(path) from error
    return text


def _remove(path: Path) -> None:
    """Remove a private file the section no longer fills, if it exists.

    Args:
        path: The file.

    Raises:
        ConfigurationError: The file cannot be removed.
    """
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        raise ConfigurationError(f"{path.name} cannot be removed: {error.strerror}") from error


def unreadable_file_error(path: Path) -> ProfileFileUnreadableError:
    """Say a file of the section cannot be read, by its name only.

    Args:
        path: The file.

    Returns:
        The error to raise.
    """
    return ProfileFileUnreadableError(
        f"{path.name} cannot be read: fix the file before saving this section"
    )


def check_readable(path: Path, model: type[BaseModel]) -> None:
    """Refuse to replace a file of a section the coach cannot read.

    It may hold what the athlete wrote by hand and has yet to fix, which a save would
    erase unseen.

    Args:
        path: The file; one that does not exist is written new.
        model: The record the file holds.

    Raises:
        ProfileFileUnreadableError: The file exists but the coach cannot read it.
    """
    if not path.exists():
        return
    try:
        model.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise unreadable_file_error(path) from error
