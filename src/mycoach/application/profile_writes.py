"""Profile edits: each section saved rewrites its private file, under the write lock.

A file is read under the lock, changed by the section's edit, then replaced all at once.
Every writer of the app holds the same lock, so the last save wins only against the athlete
editing the file by hand. A file that exists but cannot be read is never rewritten: the
athlete fixes it first, as the page says.
"""

import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError

from mycoach.application.profile import athlete_profile
from mycoach.application.settings import references_path, write_lock
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private
from mycoach.errors import ProfileFileUnreadableError
from mycoach.profile_edits import MorphologyEdit, with_weight
from mycoach.profile_reading import JsonObject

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
    _rewrite_object(references_path(), lambda references: with_weight(references, edit, today))
    return athlete_profile()


def _rewrite_object(path: Path, change: Callable[[JsonObject], JsonObject]) -> None:
    """Rewrite a private JSON object file, under the write lock.

    Args:
        path: The file; one that does not exist is written new.
        change: Gives the file as it is after the edit.

    Raises:
        ProfileFileUnreadableError: The file exists but cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    with write_lock().held():
        after = change(_read_object(path))
        text = json.dumps(after.root, indent=JSON_INDENT, ensure_ascii=False) + "\n"
        replace_private(path, text)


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
        raise ProfileFileUnreadableError(
            f"{path.name} cannot be read: fix the file before saving this section"
        ) from error
