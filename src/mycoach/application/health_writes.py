"""The Health section edit: the health file, under the write lock.

A file that exists but cannot be read is never rewritten: the athlete fixes it first, as
the page says. A last episode is never after today.
"""

import datetime as dt

from mycoach.application.profile import athlete_profile
from mycoach.application.profile_writes import JSON_INDENT, check_readable
from mycoach.application.settings import health_path, write_lock
from mycoach.athlete_health import AthleteHealth, HealthEdit, health_of
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private
from mycoach.errors import ErrorValues, FutureDayError


def save_health(edit: HealthEdit) -> AthleteProfile:
    """Save the body areas at risk of the Health section.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        FutureDayError: A last episode is said after today.
        ProfileFileUnreadableError: The health file cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    future = edit.episodes_after(dt.datetime.now().astimezone().date())
    if future:
        raise FutureDayError(
            f"{', '.join(future)}: a last episode cannot be after today",
            values=ErrorValues(names=tuple(future)),
        )
    with write_lock().held():
        path = health_path()
        check_readable(path, AthleteHealth)
        replace_private(path, health_of(edit).model_dump_json(indent=JSON_INDENT) + "\n")
    return athlete_profile()
