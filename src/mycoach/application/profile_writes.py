"""Profile edits: each section saved rewrites its private files, under the write lock.

A file is read under the lock, changed by the section's edit, then replaced all at once.
Every writer of the app holds the same lock, so the last save wins only against the athlete
editing the file by hand. A file that exists but cannot be read is never rewritten: the
athlete fixes it first, as the page says.
"""

import datetime as dt
import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mycoach.application.profile import athlete_profile
from mycoach.application.settings import races_path, references_path, write_lock
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private
from mycoach.errors import ErrorValues, PastRaceError, ProfileFileUnreadableError
from mycoach.goals_edit import GoalsEdit, races_of
from mycoach.profile_edits import MorphologyEdit, with_weight
from mycoach.profile_reading import JsonObject
from mycoach.races import TargetRace, TargetRaces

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
        write_object(path, with_weight(read_object(path), edit, today))
    return athlete_profile()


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
                f"{', '.join(before)}: a race cannot be added or moved before today",
                values=ErrorValues(names=tuple(before)),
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


def write_object(path: Path, content: JsonObject) -> None:
    """Replace a private JSON object file all at once; the caller holds the write lock.

    Args:
        path: The file; one that does not exist is written new.
        content: What it holds after the edit.

    Raises:
        ConfigurationError: The file cannot be written.
    """
    replace_private(path, json.dumps(content.root, indent=JSON_INDENT, ensure_ascii=False) + "\n")


def read_object(path: Path) -> JsonObject:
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


def unreadable_file_error(path: Path) -> ProfileFileUnreadableError:
    """Say a file of the section cannot be read, by its name only.

    Args:
        path: The file.

    Returns:
        The error to raise.
    """
    return ProfileFileUnreadableError(
        f"{path.name} cannot be read: fix the file before saving this section",
        values=ErrorValues(names=(path.name,)),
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
