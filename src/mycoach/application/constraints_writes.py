"""The Constraints and availability edit: the whole constraints file, under the write lock.

The memory writes the same file when the athlete accepts a commitment told in the chat;
both hold the write lock, so the last write wins. A file that exists but cannot be read
is never rewritten: the athlete fixes it first, as the page says.
"""

from pathlib import Path

from pydantic import ValidationError

from mycoach.application.profile import athlete_profile
from mycoach.application.profile_writes import JSON_INDENT, unreadable_file_error
from mycoach.application.settings import constraints_path, write_lock
from mycoach.athlete_profile import AthleteProfile
from mycoach.constraints import AthleteConstraints
from mycoach.constraints_edit import ConstraintsEdit, constraints_of
from mycoach.disk import replace_private


def save_constraints(edit: ConstraintsEdit) -> AthleteProfile:
    """Save the Constraints and availability section: the whole constraints file.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        ProfileFileUnreadableError: The constraints file cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    with write_lock().held():
        path = constraints_path()
        _check_readable(path)
        replace_private(path, constraints_of(edit).model_dump_json(indent=JSON_INDENT) + "\n")
    return athlete_profile()


def _check_readable(path: Path) -> None:
    """Refuse to replace a constraints file the coach cannot read.

    It may hold what the athlete wrote by hand and has yet to fix, which a save would
    erase unseen.

    Args:
        path: The constraints file; one that does not exist is written new.

    Raises:
        ProfileFileUnreadableError: The file exists but the coach cannot read it.
    """
    if not path.exists():
        return
    try:
        AthleteConstraints.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise unreadable_file_error(path) from error
