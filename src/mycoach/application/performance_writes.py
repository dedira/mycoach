"""The Performance section saved: the heart rate file and the training references.

Both files are written under the write lock, the heart rate file first; when the training
references cannot be written after it, the heart rate file is put back as it was.
"""

import datetime as dt
import logging
from pathlib import Path

from mycoach.application.profile import athlete_profile
from mycoach.application.profile_writes import (
    JSON_INDENT,
    read_object,
    unreadable_file_error,
    write_object,
)
from mycoach.application.settings import heart_rate_path, references_path, write_lock
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private
from mycoach.errors import ConfigurationError, ErrorValues, FutureDayError
from mycoach.heart_rate import HeartRateProfile
from mycoach.profile_edits import PerformanceEdit, heart_rate_of, with_performance

LOGGER = logging.getLogger(__name__)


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
        raise FutureDayError(
            f"{', '.join(future)}: a test day cannot be after today",
            values=ErrorValues(names=tuple(future)),
        )
    with write_lock().held():
        references = read_object(references_path())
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
            write_object(references_path(), with_performance(references, edit))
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
