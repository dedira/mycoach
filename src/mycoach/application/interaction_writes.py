"""The Interaction preferences edit: the interaction file, under the write lock.

A file that exists but cannot be read is never rewritten: the athlete fixes it first, as
the page says.
"""

from mycoach.application.profile import athlete_profile
from mycoach.application.profile_writes import JSON_INDENT, check_readable
from mycoach.application.settings import interaction_path, write_lock
from mycoach.athlete_interaction import AthleteInteraction, InteractionEdit, interaction_of
from mycoach.athlete_profile import AthleteProfile
from mycoach.disk import replace_private


def save_interaction(edit: InteractionEdit) -> AthleteProfile:
    """Save the answer length and the rationale mode of the Interaction preferences section.

    Args:
        edit: The section as the athlete saves it.

    Returns:
        The profile, read again after the edit.

    Raises:
        ProfileFileUnreadableError: The interaction file cannot be read.
        ConfigurationError: The file cannot be written.
        WriteLockTimeoutError: Another writer held the write lock too long.
    """
    with write_lock().held():
        path = interaction_path()
        check_readable(path, AthleteInteraction)
        replace_private(path, interaction_of(edit).model_dump_json(indent=JSON_INDENT) + "\n")
    return athlete_profile()
