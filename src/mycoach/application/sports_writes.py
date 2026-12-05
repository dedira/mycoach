"""The Profile section edit: the sports file, under the write lock.

A file that exists but cannot be read is never rewritten: the athlete fixes it first, as
the page says.
"""

from pydantic import ValidationError

from mycoach.application.profile import athlete_profile
from mycoach.application.profile_writes import JSON_INDENT, unreadable_file_error
from mycoach.application.settings import sports_path, write_lock
from mycoach.athlete_profile import AthleteProfile
from mycoach.athlete_sports import AthleteSports, SportsEdit, sports_of
from mycoach.disk import replace_private


def save_sports(edit: SportsEdit) -> AthleteProfile:
    """Save the sports of the Profile section, each with its role and level.

    Args:
        edit: The sports as the athlete saves them.

    Returns:
        The profile, read again after the edit.

    Raises:
        ProfileFileUnreadableError: The sports file cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    with write_lock().held():
        path = sports_path()
        if path.exists():
            try:
                AthleteSports.model_validate_json(path.read_bytes())
            except (OSError, ValidationError) as error:
                raise unreadable_file_error(path) from error
        replace_private(path, sports_of(edit).model_dump_json(indent=JSON_INDENT) + "\n")
    return athlete_profile()
